use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{delete, get, post},
};
use chrono::{Local, NaiveDate, NaiveDateTime};
use rust_decimal::Decimal;
use serde::Deserialize;
use serde_json::{json, Value};

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route(
            "/api/statements",
            get(list_statements).post(create_statement),
        )
        // static before /{id}
        .route("/api/statements/backfill-ledger", post(backfill_ledger))
        .route(
            "/api/statements/{id}",
            get(get_statement).delete(delete_statement),
        )
        .route("/api/statements/{id}/items", post(add_items))
        .route(
            "/api/statements/{id}/items/{item_id}",
            delete(delete_item).patch(update_item),
        )
        .route("/api/statements/{id}/auto-match", post(auto_match))
        .route(
            "/api/statements/{id}/items/{item_id}/match",
            post(manual_match),
        )
        .route(
            "/api/statements/{id}/items/{item_id}/unmatch",
            post(unmatch_item),
        )
        .route("/api/statements/{id}/reconcile", post(reconcile))
        .route("/api/statements/{id}/summary", get(get_summary))
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct StatementRow {
    id: i32,
    insurance_company_id: i32,
    statement_month: String,
    statement_date: Option<NaiveDate>,
    reported_premium: Option<Decimal>,
    reported_commission: Option<Decimal>,
    status: String,
    file_name: Option<String>,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
    uploaded_by: Option<i32>,
    reconciled_at: Option<NaiveDateTime>,
    reconciled_by: Option<i32>,
    company_name: Option<String>,
}

fn statement_to_json(s: &StatementRow) -> Value {
    json!({
        "id": s.id,
        "insurance_company_id": s.insurance_company_id,
        "statement_month": s.statement_month,
        "statement_date": s.statement_date,
        "reported_premium": s.reported_premium,
        "reported_commission": s.reported_commission,
        "status": s.status,
        "file_name": s.file_name,
        "notes": s.notes,
        "created_at": s.created_at,
        "uploaded_by": s.uploaded_by,
        "reconciled_at": s.reconciled_at,
        "reconciled_by": s.reconciled_by,
        "insurance_company_name": s.company_name,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct StatementItemRow {
    id: i32,
    statement_id: i32,
    raw_policy_number: String,
    raw_transaction_type: Option<String>,
    raw_premium: Option<Decimal>,
    raw_commission_rate: Option<Decimal>,
    raw_commission: Decimal,
    raw_insured_name: Option<String>,
    policy_id: Option<i32>,
    policy_event_id: Option<i32>,
    match_status: String,
    discrepancy_amount: Option<Decimal>,
    ledger_entry_id: Option<i32>,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
    // from join
    policy_number: Option<String>,
}

fn item_to_json(i: &StatementItemRow) -> Value {
    json!({
        "id": i.id,
        "statement_id": i.statement_id,
        "raw_policy_number": i.raw_policy_number,
        "raw_transaction_type": i.raw_transaction_type,
        "raw_premium": i.raw_premium,
        "raw_commission_rate": i.raw_commission_rate,
        "raw_commission": i.raw_commission,
        "raw_insured_name": i.raw_insured_name,
        "policy_id": i.policy_id,
        "policy_event_id": i.policy_event_id,
        "match_status": i.match_status,
        "discrepancy_amount": i.discrepancy_amount,
        "ledger_entry_id": i.ledger_entry_id,
        "notes": i.notes,
        "created_at": i.created_at,
        "policy_number": i.policy_number,
    })
}

// ═══════════════════════════════════════════════════════════════════════════════
// STATEMENT ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

#[derive(Debug, Deserialize)]
pub struct StatementListParams {
    pub insurance_company_id: Option<i32>,
    pub status: Option<String>,
    pub year: Option<i32>,
}

pub async fn list_statements(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<StatementListParams>,
) -> ApiResult<Json<Value>> {
    let year_pattern = params.year.map(|y| format!("{y}-%"));

    let rows = sqlx::query_as::<_, StatementRow>(
        "SELECT s.id, s.insurance_company_id, s.statement_month, s.statement_date,
                s.reported_premium, s.reported_commission, s.status,
                s.file_name, s.notes, s.created_at, s.uploaded_by,
                s.reconciled_at, s.reconciled_by,
                ic.name AS company_name
         FROM insurer_statements s
         LEFT JOIN insurance_company ic ON ic.id = s.insurance_company_id
         WHERE ($1::int IS NULL OR s.insurance_company_id = $1)
           AND ($2::text IS NULL OR s.status = $2)
           AND ($3::text IS NULL OR s.statement_month LIKE $3)
         ORDER BY s.statement_month DESC, s.created_at DESC",
    )
    .bind(params.insurance_company_id)
    .bind(params.status.as_deref())
    .bind(year_pattern.as_deref())
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = rows.iter().map(statement_to_json).collect();
    let count = data.len();
    Ok(Json(json!({ "success": true, "statements": data, "count": count })))
}

pub async fn create_statement(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let insurance_company_id = body["insurance_company_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "insurance_company_id is required".to_owned(),
        ))? as i32;
    let statement_month = body["statement_month"]
        .as_str()
        .filter(|s| s.len() == 7)
        .ok_or(AppError::BadRequest(
            "statement_month is required (YYYY-MM)".to_owned(),
        ))?
        .to_owned();

    // Uniqueness check: (insurance_company_id, statement_month)
    let exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM insurer_statements
          WHERE insurance_company_id = $1 AND statement_month = $2)",
    )
    .bind(insurance_company_id)
    .bind(&statement_month)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    if exists {
        return Err(AppError::Conflict(format!(
            "Statement for company {insurance_company_id} and month {statement_month} already exists"
        )));
    }

    let id: i32 = sqlx::query_scalar!(
        "INSERT INTO insurer_statements
            (insurance_company_id, statement_month, statement_date,
             reported_premium, reported_commission,
             status, file_name, notes, uploaded_by)
         VALUES ($1,$2,$3,$4,$5,'uploaded',$6,$7,$8)
         RETURNING id",
        insurance_company_id,
        statement_month,
        body["statement_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["reported_premium"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["reported_commission"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["file_name"].as_str(),
        body["notes"].as_str(),
        user.id,
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_statement(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({
        "success": true,
        "statement": statement_to_json(&row),
        "message": "Statement created successfully",
    })))
}

pub async fn get_statement(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = fetch_statement(&state.db, id)
        .await?
        .ok_or(AppError::NotFound)?;
    let items = fetch_items(&state.db, id).await?;
    let items_json: Vec<Value> = items.iter().map(item_to_json).collect();

    Ok(Json(json!({
        "success": true,
        "statement": statement_to_json(&row),
        "items": items_json,
    })))
}

pub async fn delete_statement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let status: Option<String> =
        sqlx::query_scalar!("SELECT status FROM insurer_statements WHERE id = $1", id)
            .fetch_optional(&state.db)
            .await
            .map_err(AppError::Database)?;

    match status.as_deref() {
        None => return Err(AppError::NotFound),
        Some("reconciled") => {
            return Err(AppError::BadRequest(
                "Cannot delete a reconciled statement".to_owned(),
            ))
        }
        _ => {}
    }

    sqlx::query!("DELETE FROM insurer_statements WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "message": "Statement deleted" })))
}

// ─── Items ────────────────────────────────────────────────────────────────────

pub async fn add_items(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    // Verify statement exists
    let exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM insurer_statements WHERE id = $1)",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    if !exists {
        return Err(AppError::NotFound);
    }

    let items = body
        .as_array()
        .or_else(|| body["items"].as_array())
        .ok_or(AppError::BadRequest("items array is required".to_owned()))?;

    let mut inserted = 0i32;
    for item in items {
        let raw_policy_number = item["raw_policy_number"]
            .as_str()
            .ok_or(AppError::BadRequest(
                "raw_policy_number is required in each item".to_owned(),
            ))?;
        let raw_commission: Decimal = item["raw_commission"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok())
            .ok_or(AppError::BadRequest(
                "raw_commission is required in each item".to_owned(),
            ))?;

        sqlx::query!(
            "INSERT INTO statement_items
                (statement_id, raw_policy_number, raw_transaction_type,
                 raw_premium, raw_commission_rate, raw_commission,
                 raw_insured_name, notes, match_status)
             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,'unmatched')",
            id,
            raw_policy_number,
            item["raw_transaction_type"].as_str(),
            item["raw_premium"]
                .as_f64()
                .and_then(|v| Decimal::try_from(v).ok()),
            item["raw_commission_rate"]
                .as_f64()
                .and_then(|v| Decimal::try_from(v).ok()),
            raw_commission,
            item["raw_insured_name"].as_str(),
            item["notes"].as_str(),
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

        inserted += 1;
    }

    let current_items = fetch_items(&state.db, id).await?;
    let current_json: Vec<Value> = current_items.iter().map(item_to_json).collect();

    Ok(Json(json!({
        "success": true,
        "inserted": inserted,
        "items": current_json,
        "message": format!("{inserted} items added"),
    })))
}

pub async fn delete_item(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path((statement_id, item_id)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    let deleted = sqlx::query!(
        "DELETE FROM statement_items WHERE id = $1 AND statement_id = $2",
        item_id,
        statement_id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Item deleted" })))
}

pub async fn update_item(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path((statement_id, item_id)): Path<(i32, i32)>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let updated = sqlx::query!(
        "UPDATE statement_items SET
            raw_policy_number    = COALESCE($1, raw_policy_number),
            raw_transaction_type = COALESCE($2, raw_transaction_type),
            raw_premium          = COALESCE($3, raw_premium),
            raw_commission_rate  = COALESCE($4, raw_commission_rate),
            raw_commission       = COALESCE($5, raw_commission),
            raw_insured_name     = COALESCE($6, raw_insured_name),
            notes                = COALESCE($7, notes)
         WHERE id = $8 AND statement_id = $9",
        body["raw_policy_number"].as_str(),
        body["raw_transaction_type"].as_str(),
        body["raw_premium"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["raw_commission_rate"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["raw_commission"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["raw_insured_name"].as_str(),
        body["notes"].as_str(),
        item_id,
        statement_id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    // Return updated item
    let item = sqlx::query_as::<_, StatementItemRow>(
        "SELECT si.id, si.statement_id, si.raw_policy_number, si.raw_transaction_type,
                si.raw_premium, si.raw_commission_rate, si.raw_commission,
                si.raw_insured_name, si.policy_id, si.policy_event_id,
                si.match_status, si.discrepancy_amount, si.ledger_entry_id,
                si.notes, si.created_at,
                p.policy_number
         FROM statement_items si
         LEFT JOIN policy p ON p.id = si.policy_id
         WHERE si.id = $1",
    )
    .bind(item_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(json!({ "success": true, "item": item_to_json(&item) })))
}

// ─── Matching ─────────────────────────────────────────────────────────────────

pub async fn auto_match(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    // Load statement + its unmatched items
    let stmt = fetch_statement(&state.db, id)
        .await?
        .ok_or(AppError::NotFound)?;

    let items = sqlx::query_as::<_, StatementItemRow>(
        "SELECT si.id, si.statement_id, si.raw_policy_number, si.raw_transaction_type,
                si.raw_premium, si.raw_commission_rate, si.raw_commission,
                si.raw_insured_name, si.policy_id, si.policy_event_id,
                si.match_status, si.discrepancy_amount, si.ledger_entry_id,
                si.notes, si.created_at,
                p.policy_number
         FROM statement_items si
         LEFT JOIN policy p ON p.id = si.policy_id
         WHERE si.statement_id = $1 AND si.match_status = 'unmatched'",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut matched = 0i32;
    let mut discrepancies = 0i32;
    let mut errors: Vec<Value> = Vec::new();

    for item in &items {
        // Find Policy by policy_number + insurance_company_id
        let policy: Option<(i32,)> = sqlx::query_as(
            "SELECT id FROM policy
             WHERE policy_number = $1 AND insurance_company_id = $2",
        )
        .bind(&item.raw_policy_number)
        .bind(stmt.insurance_company_id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?;

        let Some((policy_id,)) = policy else {
            errors.push(json!({
                "item_id": item.id,
                "raw_policy_number": item.raw_policy_number,
                "error": "Policy not found",
            }));
            continue;
        };

        // Find PolicyEvent by policy_id + statement_month (+ tx_type if provided)
        #[derive(sqlx::FromRow)]
        struct EventRow {
            id: i32,
            premium: Option<Decimal>,
            commission_rate: Option<Decimal>,
        }

        let event: Option<EventRow> = if let Some(tx) = &item.raw_transaction_type {
            sqlx::query_as(
                "SELECT id, premium, commission_rate FROM policy_event
                 WHERE policy_id = $1 AND statement_month = $2 AND transaction_type = $3
                   AND deleted_at IS NULL
                 ORDER BY transaction_date DESC LIMIT 1",
            )
            .bind(policy_id)
            .bind(&stmt.statement_month)
            .bind(tx)
            .fetch_optional(&state.db)
            .await
            .map_err(AppError::Database)?
        } else {
            sqlx::query_as(
                "SELECT id, premium, commission_rate FROM policy_event
                 WHERE policy_id = $1 AND statement_month = $2
                   AND deleted_at IS NULL
                 ORDER BY transaction_date DESC LIMIT 1",
            )
            .bind(policy_id)
            .bind(&stmt.statement_month)
            .fetch_optional(&state.db)
            .await
            .map_err(AppError::Database)?
        };

        let Some(event) = event else {
            errors.push(json!({
                "item_id": item.id,
                "raw_policy_number": item.raw_policy_number,
                "error": format!("No policy event found for month {}", stmt.statement_month),
            }));
            continue;
        };

        // Compute discrepancy
        let expected = event.premium.unwrap_or(Decimal::ZERO)
            * event.commission_rate.unwrap_or(Decimal::ZERO);
        let discrepancy = (item.raw_commission - expected).round_dp(2);

        sqlx::query!(
            "UPDATE statement_items SET
                policy_id          = $1,
                policy_event_id    = $2,
                match_status       = 'auto',
                discrepancy_amount = $3
             WHERE id = $4",
            policy_id,
            event.id,
            discrepancy,
            item.id,
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

        matched += 1;
        if !discrepancy.is_zero() {
            discrepancies += 1;
        }
    }

    // Advance status from 'uploaded' → 'in_review'
    sqlx::query!(
        "UPDATE insurer_statements SET status = 'in_review'
         WHERE id = $1 AND status = 'uploaded'",
        id
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_items: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM statement_items WHERE statement_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);

    Ok(Json(json!({
        "success": true,
        "matched": matched,
        "discrepancies": discrepancies,
        "unmatched_errors": errors,
        "total_items": total_items,
        "message": format!("{matched} items auto-matched"),
    })))
}

pub async fn manual_match(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path((statement_id, item_id)): Path<(i32, i32)>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let policy_id = body["policy_id"]
        .as_i64()
        .ok_or(AppError::BadRequest("policy_id is required".to_owned()))? as i32;
    let policy_event_id = body["policy_event_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "policy_event_id is required".to_owned(),
        ))? as i32;

    // Get item's raw_commission
    let raw_commission: Option<Decimal> = sqlx::query_scalar(
        "SELECT raw_commission FROM statement_items WHERE id = $1 AND statement_id = $2",
    )
    .bind(item_id)
    .bind(statement_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?;

    let raw_commission = raw_commission.ok_or(AppError::NotFound)?;

    // Expected commission from event
    #[derive(sqlx::FromRow)]
    struct EventComm {
        premium: Option<Decimal>,
        commission_rate: Option<Decimal>,
    }
    let event: Option<EventComm> = sqlx::query_as(
        "SELECT premium, commission_rate FROM policy_event WHERE id = $1",
    )
    .bind(policy_event_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?;

    let discrepancy = event.map(|e| {
        let expected = e.premium.unwrap_or(Decimal::ZERO) * e.commission_rate.unwrap_or(Decimal::ZERO);
        (raw_commission - expected).round_dp(2)
    });

    let updated = sqlx::query!(
        "UPDATE statement_items SET
            policy_id          = $1,
            policy_event_id    = $2,
            match_status       = 'manual',
            discrepancy_amount = $3
         WHERE id = $4 AND statement_id = $5",
        policy_id,
        policy_event_id,
        discrepancy,
        item_id,
        statement_id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({
        "success": true,
        "discrepancy": discrepancy,
        "message": "Item matched",
    })))
}

pub async fn unmatch_item(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path((statement_id, item_id)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    let updated = sqlx::query!(
        "UPDATE statement_items SET
            policy_id          = NULL,
            policy_event_id    = NULL,
            match_status       = 'unmatched',
            discrepancy_amount = NULL,
            ledger_entry_id    = NULL
         WHERE id = $1 AND statement_id = $2",
        item_id,
        statement_id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Item unmatched" })))
}

// ─── Reconcile ────────────────────────────────────────────────────────────────

pub async fn reconcile(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let allow_unmatched = body["allow_unmatched"].as_bool().unwrap_or(false);

    // Load statement
    let stmt = fetch_statement(&state.db, id)
        .await?
        .ok_or(AppError::NotFound)?;

    if stmt.status == "reconciled" {
        return Err(AppError::BadRequest(
            "Statement is already reconciled".to_owned(),
        ));
    }

    // Count unmatched
    let unmatched_count: i64 = sqlx::query_scalar!(
        "SELECT COUNT(*) FROM statement_items
         WHERE statement_id = $1 AND match_status = 'unmatched'",
        id
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?
    .unwrap_or(0);

    if !allow_unmatched && unmatched_count > 0 {
        return Err(AppError::BadRequest(format!(
            "{unmatched_count} unmatched items remain. \
             Set allow_unmatched=true to reconcile anyway."
        )));
    }

    // Fetch matched items
    let matched_items = sqlx::query_as::<_, StatementItemRow>(
        "SELECT si.id, si.statement_id, si.raw_policy_number, si.raw_transaction_type,
                si.raw_premium, si.raw_commission_rate, si.raw_commission,
                si.raw_insured_name, si.policy_id, si.policy_event_id,
                si.match_status, si.discrepancy_amount, si.ledger_entry_id,
                si.notes, si.created_at,
                p.policy_number
         FROM statement_items si
         LEFT JOIN policy p ON p.id = si.policy_id
         WHERE si.statement_id = $1
           AND si.match_status IN ('auto', 'manual')
           AND si.ledger_entry_id IS NULL",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let today = Local::now().date_naive();
    let entry_date = stmt.statement_date.unwrap_or(today);

    let mut ledger_entries = 0i32;
    let mut has_discrepancy = unmatched_count > 0;

    for item in &matched_items {
        if let Some(disc) = item.discrepancy_amount {
            if !disc.is_zero() {
                has_discrepancy = true;
            }
        }

        let entry_id: i32 = sqlx::query_scalar!(
            "INSERT INTO billing_ledger
                (policy_id, policy_event_id, insurance_company_id,
                 entry_type, amount, entry_date, statement_month, reconciled,
                 notes, created_by)
             VALUES ($1,$2,$3,'COMMISSION_RECEIVED',$4,$5,$6, true, $7, $8)
             RETURNING id",
            item.policy_id,
            item.policy_event_id,
            stmt.insurance_company_id,
            item.raw_commission,
            entry_date,
            stmt.statement_month,
            item.notes.as_deref().and(Some("Reconciled via statement")),
            user.id,
        )
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

        sqlx::query!(
            "UPDATE statement_items SET ledger_entry_id = $1 WHERE id = $2",
            entry_id,
            item.id,
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

        ledger_entries += 1;
    }

    // Check all items for existing discrepancies too
    let disc_count: i64 = sqlx::query_scalar!(
        "SELECT COUNT(*) FROM statement_items
         WHERE statement_id = $1 AND discrepancy_amount IS NOT NULL AND discrepancy_amount != 0",
        id
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?
    .unwrap_or(0);

    if disc_count > 0 {
        has_discrepancy = true;
    }

    let final_status = if has_discrepancy {
        "discrepancy"
    } else {
        "reconciled"
    };

    sqlx::query!(
        "UPDATE insurer_statements SET
            status        = $1,
            reconciled_at = NOW(),
            reconciled_by = $2
         WHERE id = $3",
        final_status,
        user.id,
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "status": final_status,
        "ledger_entries_created": ledger_entries,
        "has_discrepancy": has_discrepancy,
        "message": format!("Statement reconciled with status '{final_status}'"),
    })))
}

pub async fn get_summary(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let stmt = fetch_statement(&state.db, id)
        .await?
        .ok_or(AppError::NotFound)?;

    #[derive(sqlx::FromRow)]
    struct SummaryStats {
        total_items: Option<i64>,
        matched_items: Option<i64>,
        unmatched_items: Option<i64>,
        total_raw_commission: Option<Decimal>,
        total_expected_commission: Option<Decimal>,
        total_discrepancy: Option<Decimal>,
    }

    let stats: SummaryStats = sqlx::query_as(
        "SELECT
            COUNT(*) AS total_items,
            COUNT(*) FILTER (WHERE match_status != 'unmatched') AS matched_items,
            COUNT(*) FILTER (WHERE match_status = 'unmatched') AS unmatched_items,
            SUM(raw_commission) AS total_raw_commission,
            SUM(COALESCE(raw_premium, 0) * COALESCE(raw_commission_rate, 0)) AS total_expected_commission,
            SUM(COALESCE(discrepancy_amount, 0)) AS total_discrepancy
         FROM statement_items
         WHERE statement_id = $1",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "statement": statement_to_json(&stmt),
        "summary": {
            "total_items": stats.total_items.unwrap_or(0),
            "matched_items": stats.matched_items.unwrap_or(0),
            "unmatched_items": stats.unmatched_items.unwrap_or(0),
            "total_raw_commission": stats.total_raw_commission.unwrap_or(Decimal::ZERO),
            "total_expected_commission": stats.total_expected_commission.unwrap_or(Decimal::ZERO),
            "total_discrepancy": stats.total_discrepancy.unwrap_or(Decimal::ZERO),
            "reported_commission": stmt.reported_commission,
            "reported_premium": stmt.reported_premium,
        },
    })))
}

// ─── Backfill ─────────────────────────────────────────────────────────────────

pub async fn backfill_ledger(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let start_month = body["start_month"]
        .as_str()
        .filter(|s| s.len() == 7)
        .ok_or(AppError::BadRequest(
            "start_month is required (YYYY-MM)".to_owned(),
        ))?;
    let end_month = body["end_month"]
        .as_str()
        .filter(|s| s.len() == 7)
        .ok_or(AppError::BadRequest(
            "end_month is required (YYYY-MM)".to_owned(),
        ))?;

    // Find reconciled items in range that have no ledger entry
    let items = sqlx::query_as::<_, StatementItemRow>(
        "SELECT si.id, si.statement_id, si.raw_policy_number, si.raw_transaction_type,
                si.raw_premium, si.raw_commission_rate, si.raw_commission,
                si.raw_insured_name, si.policy_id, si.policy_event_id,
                si.match_status, si.discrepancy_amount, si.ledger_entry_id,
                si.notes, si.created_at,
                p.policy_number
         FROM statement_items si
         INNER JOIN insurer_statements s ON s.id = si.statement_id
         LEFT JOIN policy p ON p.id = si.policy_id
         WHERE s.statement_month >= $1 AND s.statement_month <= $2
           AND si.match_status IN ('auto', 'manual')
           AND si.ledger_entry_id IS NULL",
    )
    .bind(start_month)
    .bind(end_month)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut created = 0i32;
    let today = Local::now().date_naive();

    for item in &items {
        // Get statement_month + insurance_company_id
        #[derive(sqlx::FromRow)]
        struct StmtInfo {
            statement_month: String,
            insurance_company_id: i32,
            statement_date: Option<NaiveDate>,
        }
        let info: Option<StmtInfo> = sqlx::query_as(
            "SELECT statement_month, insurance_company_id, statement_date
             FROM insurer_statements WHERE id = $1",
        )
        .bind(item.statement_id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?;

        let Some(info) = info else { continue };
        let entry_date = info.statement_date.unwrap_or(today);

        let entry_id: i32 = sqlx::query_scalar!(
            "INSERT INTO billing_ledger
                (policy_id, policy_event_id, insurance_company_id,
                 entry_type, amount, entry_date, statement_month, reconciled,
                 notes, created_by)
             VALUES ($1,$2,$3,'COMMISSION_RECEIVED',$4,$5,$6, true,
                     'Backfilled via ledger backfill', $7)
             RETURNING id",
            item.policy_id,
            item.policy_event_id,
            info.insurance_company_id,
            item.raw_commission,
            entry_date,
            info.statement_month,
            user.id,
        )
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

        sqlx::query!(
            "UPDATE statement_items SET ledger_entry_id = $1 WHERE id = $2",
            entry_id,
            item.id
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

        created += 1;
    }

    Ok(Json(json!({
        "success": true,
        "entries_created": created,
        "message": format!("{created} ledger entries backfilled"),
    })))
}

// ─── Private helpers ──────────────────────────────────────────────────────────

async fn fetch_statement(
    db: &sqlx::PgPool,
    id: i32,
) -> Result<Option<StatementRow>, AppError> {
    sqlx::query_as::<_, StatementRow>(
        "SELECT s.id, s.insurance_company_id, s.statement_month, s.statement_date,
                s.reported_premium, s.reported_commission, s.status,
                s.file_name, s.notes, s.created_at, s.uploaded_by,
                s.reconciled_at, s.reconciled_by,
                ic.name AS company_name
         FROM insurer_statements s
         LEFT JOIN insurance_company ic ON ic.id = s.insurance_company_id
         WHERE s.id = $1",
    )
    .bind(id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)
}

async fn fetch_items(
    db: &sqlx::PgPool,
    statement_id: i32,
) -> Result<Vec<StatementItemRow>, AppError> {
    sqlx::query_as::<_, StatementItemRow>(
        "SELECT si.id, si.statement_id, si.raw_policy_number, si.raw_transaction_type,
                si.raw_premium, si.raw_commission_rate, si.raw_commission,
                si.raw_insured_name, si.policy_id, si.policy_event_id,
                si.match_status, si.discrepancy_amount, si.ledger_entry_id,
                si.notes, si.created_at,
                p.policy_number
         FROM statement_items si
         LEFT JOIN policy p ON p.id = si.policy_id
         WHERE si.statement_id = $1
         ORDER BY si.id",
    )
    .bind(statement_id)
    .fetch_all(db)
    .await
    .map_err(AppError::Database)
}
