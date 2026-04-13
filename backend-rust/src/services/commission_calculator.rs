/// Commission calculation service.
///
/// Mirrors `app/services/commission_calculator.py`.
///
/// Called whenever a `PolicyEvent` is created or updated.  All DB writes
/// happen inside the transaction the caller provides so the entire operation
/// is atomic.
///
/// # Algorithm
///
/// 1. `gross = event.premium × agreement.commission_rate / 100`
/// 2. `brokerage_amount = gross × structure.brokerage_pct / 100`
/// 3. `branch_amount    = gross × structure.branch_pct    / 100`
/// 4. `user_amount      = gross × structure.user_pct      / 100`
/// 5. Upsert `CommissionCalculation` row.
/// 6. Upsert two `BillingLedger` entries:
///    - `PREMIUM_RECEIVABLE` (debit `event.premium`)
///    - `COMMISSION_EARNED`  (credit `gross`)
use rust_decimal::Decimal;
use sqlx::{PgPool, Postgres, Transaction};

use crate::error::AppError;

/// Minimal view of the fields needed from a `PolicyEvent`.
#[derive(Debug)]
pub struct PolicyEventInput {
    pub id: i32,
    pub policy_id: i32,
    pub premium: Decimal,
    pub transaction_type: String,
}

/// Minimal view of the active `CommissionCompanyAgreement`.
#[derive(Debug)]
pub struct AgreementInput {
    pub id: i32,
    pub commission_rate: Decimal,
}

/// Minimal view of the applicable `CommissionStructure`.
#[derive(Debug)]
pub struct StructureInput {
    pub id: i32,
    pub brokerage_pct: Decimal,
    pub branch_pct: Decimal,
    pub user_pct: Decimal,
}

/// Result returned to the route handler.
#[derive(Debug)]
pub struct CommissionResult {
    pub calculation_id: i32,
    pub gross_commission: Decimal,
    pub brokerage_amount: Decimal,
    pub branch_amount: Decimal,
    pub user_amount: Decimal,
}

/// Run the commission calculation and persist it inside an existing
/// transaction.
///
/// The caller is responsible for committing or rolling back `tx`.
pub async fn calculate_and_persist(
    tx: &mut Transaction<'_, Postgres>,
    event: &PolicyEventInput,
    agreement: &AgreementInput,
    structure: &StructureInput,
) -> Result<CommissionResult, AppError> {
    let hundred = Decimal::from(100u32);

    let gross = (event.premium * agreement.commission_rate / hundred)
        .round_dp(2);
    let brokerage_amount = (gross * structure.brokerage_pct / hundred).round_dp(2);
    let branch_amount    = (gross * structure.branch_pct    / hundred).round_dp(2);
    // User gets the remainder to avoid accumulating rounding error.
    let user_amount = gross - brokerage_amount - branch_amount;

    // Upsert CommissionCalculation
    let calc_id: i32 = sqlx::query_scalar(
        r#"
        INSERT INTO commission_calculations
            (policy_event_id, commission_agreement_id, commission_structure_id,
             gross_commission, brokerage_amount, branch_amount, user_amount,
             calculation_method, calculated_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, 'automatic', NOW())
        ON CONFLICT (policy_event_id)
        DO UPDATE SET
            commission_agreement_id  = EXCLUDED.commission_agreement_id,
            commission_structure_id  = EXCLUDED.commission_structure_id,
            gross_commission         = EXCLUDED.gross_commission,
            brokerage_amount         = EXCLUDED.brokerage_amount,
            branch_amount            = EXCLUDED.branch_amount,
            user_amount              = EXCLUDED.user_amount,
            calculated_at            = NOW()
        RETURNING id
        "#,
    )
    .bind(event.id)
    .bind(agreement.id)
    .bind(structure.id)
    .bind(gross)
    .bind(brokerage_amount)
    .bind(branch_amount)
    .bind(user_amount)
    .fetch_one(&mut **tx)
    .await?;

    // Upsert PREMIUM_RECEIVABLE ledger entry
    sqlx::query(
        r#"
        INSERT INTO billing_ledger
            (policy_event_id, entry_type, amount, created_at)
        VALUES ($1, 'PREMIUM_RECEIVABLE', $2, NOW())
        ON CONFLICT (policy_event_id, entry_type)
        DO UPDATE SET amount = EXCLUDED.amount
        "#,
    )
    .bind(event.id)
    .bind(event.premium)
    .execute(&mut **tx)
    .await?;

    // Upsert COMMISSION_EARNED ledger entry
    sqlx::query(
        r#"
        INSERT INTO billing_ledger
            (policy_event_id, entry_type, amount, created_at)
        VALUES ($1, 'COMMISSION_EARNED', $2, NOW())
        ON CONFLICT (policy_event_id, entry_type)
        DO UPDATE SET amount = EXCLUDED.amount
        "#,
    )
    .bind(event.id)
    .bind(gross)
    .execute(&mut **tx)
    .await?;

    Ok(CommissionResult {
        calculation_id: calc_id,
        gross_commission: gross,
        brokerage_amount,
        branch_amount,
        user_amount,
    })
}

/// High-level helper used by route handlers: loads the event and agreement
/// from the DB then calls [`calculate_and_persist`].
///
/// Silently returns `Ok(())` when the agreement has no associated structure
/// (avoids blocking the transaction for rare config gaps).
pub async fn run_for_event(
    tx: &mut Transaction<'_, Postgres>,
    event_id: i32,
    policy_id: i32,
    agreement_id: i32,
    _user_id: i32,
) -> Result<(), AppError> {
    // Load premium from the event
    let event_row = sqlx::query_as::<_, (Decimal, String)>(
        "SELECT COALESCE(premium, 0), COALESCE(transaction_type, 'NBS')
         FROM policy_event WHERE id = $1",
    )
    .bind(event_id)
    .fetch_optional(&mut **tx)
    .await
    .map_err(AppError::Database)?;

    let (premium, transaction_type) = match event_row {
        Some(r) => r,
        None => return Ok(()), // event not found — skip silently
    };

    // Load agreement commission rate
    let agreement_row = sqlx::query_as::<_, (Decimal,)>(
        "SELECT commission_rate FROM commission_company_agreements WHERE id = $1",
    )
    .bind(agreement_id)
    .fetch_optional(&mut **tx)
    .await
    .map_err(AppError::Database)?;

    let commission_rate = match agreement_row {
        Some((r,)) => r,
        None => return Ok(()), // agreement not found — skip
    };

    // Find best matching commission structure (fallback to first active)
    let structure_row = sqlx::query_as::<_, (i32, Decimal, Decimal, Decimal)>(
        r#"
        SELECT id, brokerage_pct, branch_pct, user_pct
        FROM commission_structures
        WHERE is_active = true
        ORDER BY id DESC
        LIMIT 1
        "#,
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(AppError::Database)?;

    let structure = match structure_row {
        Some((id, b, br, u)) => StructureInput {
            id,
            brokerage_pct: b,
            branch_pct: br,
            user_pct: u,
        },
        None => return Ok(()), // no structure configured — skip
    };

    let event = PolicyEventInput {
        id: event_id,
        policy_id,
        premium,
        transaction_type,
    };
    let agreement = AgreementInput {
        id: agreement_id,
        commission_rate,
    };

    let result = calculate_and_persist(tx, &event, &agreement, &structure).await?;

    // Update actual_commission on the event
    sqlx::query(
        "UPDATE policy_event SET actual_commission = $1,
         commission_calculation_id = $2 WHERE id = $3",
    )
    .bind(result.user_amount)
    .bind(result.calculation_id)
    .bind(event_id)
    .execute(&mut **tx)
    .await
    .map_err(AppError::Database)?;

    Ok(())
}

/// Find the active `CommissionCompanyAgreement` for a given insurance company,
/// line of business, transaction type, and effective date.
///
/// Returns `None` when no agreement covers the given parameters — the caller
/// should skip commission calculation and log a warning.
pub async fn find_active_agreement(
    pool: &PgPool,
    insurance_company_id: i32,
    line_of_business_id: i32,
    transaction_type: &str,
    effective_date: chrono::NaiveDate,
) -> Result<Option<AgreementInput>, AppError> {
    let row = sqlx::query_as::<_, (i32, Decimal)>(
        r#"
        SELECT id, commission_rate
        FROM commission_company_agreements
        WHERE insurance_company_id = $1
          AND line_of_business_id  = $2
          AND (transaction_types IS NULL OR $3 = ANY(transaction_types))
          AND effective_date <= $4
          AND (end_date IS NULL OR end_date > $4)
        ORDER BY effective_date DESC
        LIMIT 1
        "#,
    )
    .bind(insurance_company_id)
    .bind(line_of_business_id)
    .bind(transaction_type)
    .bind(effective_date)
    .fetch_optional(pool)
    .await?;

    Ok(row.map(|(id, commission_rate)| AgreementInput { id, commission_rate }))
}
