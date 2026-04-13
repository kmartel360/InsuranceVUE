use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{delete, get, post, put},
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
        // ── Structures (static /preview before /{id}) ─────────────────────
        .route(
            "/api/commissions/structures",
            get(list_structures).post(create_structure),
        )
        .route(
            "/api/commissions/structures/preview",
            post(preview_calculation),
        )
        .route(
            "/api/commissions/structures/{id}",
            get(get_structure)
                .put(update_structure)
                .delete(deactivate_structure),
        )
        // ── Agreements (static /conflicts before /{id}) ────────────────────
        .route(
            "/api/commissions/agreements",
            get(list_agreements).post(create_agreement),
        )
        .route(
            "/api/commissions/agreements/conflicts",
            post(check_conflicts),
        )
        .route(
            "/api/commissions/agreements/{id}",
            get(get_agreement)
                .put(update_agreement)
                .delete(delete_agreement),
        )
        .route(
            "/api/commissions/agreements/{id}/end",
            put(end_agreement),
        )
        // ── Calculations (static before /{id}) ────────────────────────────
        .route("/api/commissions/calculate", post(calculate_commission))
        .route("/api/commissions/recalculate", post(recalculate_commissions))
        .route(
            "/api/commissions/calculations/by-user/{uid}",
            get(get_user_commissions),
        )
        .route(
            "/api/commissions/calculations/by-branch/{bid}",
            get(get_branch_commissions),
        )
        .route(
            "/api/commissions/calculations/{id}",
            get(get_calculation),
        )
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct CommissionStructureRow {
    id: i32,
    name: String,
    code: String,
    description: Option<String>,
    brokerage_percentage: Decimal,
    branch_percentage: Decimal,
    user_percentage: Decimal,
    is_active: bool,
    is_default: bool,
    transaction_types: Option<String>,
    user_id: Option<i32>,
    branch_id: Option<i32>,
    effective_date: Option<NaiveDate>,
    end_date: Option<NaiveDate>,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
}

fn structure_to_json(s: &CommissionStructureRow) -> Value {
    json!({
        "id": s.id,
        "name": s.name,
        "code": s.code,
        "description": s.description,
        "brokerage_percentage": s.brokerage_percentage,
        "branch_percentage": s.branch_percentage,
        "user_percentage": s.user_percentage,
        "is_active": s.is_active,
        "is_default": s.is_default,
        "transaction_types": s.transaction_types,
        "user_id": s.user_id,
        "branch_id": s.branch_id,
        "effective_date": s.effective_date,
        "end_date": s.end_date,
        "notes": s.notes,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct CommissionAgreementRow {
    id: i32,
    insurance_company_id: i32,
    line_of_business_id: i32,
    label: Option<String>,
    transaction_types: Option<String>,
    commission_rate: Decimal,
    effective_date: NaiveDate,
    end_date: Option<NaiveDate>,
    priority: i32,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
    // optional joined names
    company_name: Option<String>,
    lob_name: Option<String>,
}

fn agreement_to_json(a: &CommissionAgreementRow) -> Value {
    json!({
        "id": a.id,
        "insurance_company_id": a.insurance_company_id,
        "line_of_business_id": a.line_of_business_id,
        "label": a.label,
        "transaction_types": a.transaction_types,
        "commission_rate": a.commission_rate,
        "effective_date": a.effective_date,
        "end_date": a.end_date,
        "priority": a.priority,
        "notes": a.notes,
        "created_at": a.created_at,
        "updated_at": a.updated_at,
        "insurance_company_name": a.company_name,
        "line_of_business_name": a.lob_name,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct CommissionCalculationRow {
    id: i32,
    policy_event_id: Option<i32>,
    policy_id: i32,
    commission_structure_id: Option<i32>,
    premium: Decimal,
    commission_rate: Decimal,
    total_commission: Decimal,
    brokerage_amount: Decimal,
    branch_amount: Decimal,
    user_amount: Decimal,
    override_reason: Option<String>,
    calculated_at: NaiveDateTime,
    calculated_by: Option<i32>,
    notes: Option<String>,
}

fn calculation_to_json(c: &CommissionCalculationRow) -> Value {
    let total = c.total_commission;
    let splits = if total.is_zero() {
        json!([])
    } else {
        let brok_pct = (c.brokerage_amount / total * Decimal::from(100)).round_dp(2);
        let br_pct = (c.branch_amount / total * Decimal::from(100)).round_dp(2);
        let usr_pct = (c.user_amount / total * Decimal::from(100)).round_dp(2);
        json!([
            {"recipient": "Brokerage", "amount": c.brokerage_amount, "percentage": brok_pct},
            {"recipient": "Branch",    "amount": c.branch_amount,    "percentage": br_pct},
            {"recipient": "Agent",     "amount": c.user_amount,      "percentage": usr_pct},
        ])
    };
    json!({
        "id": c.id,
        "policy_event_id": c.policy_event_id,
        "policy_id": c.policy_id,
        "commission_structure_id": c.commission_structure_id,
        "premium": c.premium,
        "commission_rate": c.commission_rate,
        "total_commission": c.total_commission,
        "brokerage_amount": c.brokerage_amount,
        "branch_amount": c.branch_amount,
        "user_amount": c.user_amount,
        "override_reason": c.override_reason,
        "calculated_at": c.calculated_at,
        "calculated_by": c.calculated_by,
        "notes": c.notes,
        "breakdown": {"total": total, "splits": splits},
    })
}

// ═══════════════════════════════════════════════════════════════════════════════
// COMMISSION STRUCTURE ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

#[derive(Debug, Deserialize)]
pub struct StructureListParams {
    pub is_active: Option<String>,
    pub is_default: Option<String>,
    pub user_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub search: Option<String>,
}

pub async fn list_structures(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<StructureListParams>,
) -> ApiResult<Json<Value>> {
    let is_active: Option<bool> = params.is_active.as_deref().and_then(|v| match v {
        "true" => Some(true),
        "false" => Some(false),
        _ => None,
    });
    let is_default: Option<bool> = params.is_default.as_deref().and_then(|v| match v {
        "true" => Some(true),
        "false" => Some(false),
        _ => None,
    });
    let search = params.search.map(|s| format!("%{}%", s));

    let rows = sqlx::query_as::<_, CommissionStructureRow>(
        "SELECT id, name, code, description,
                brokerage_percentage, branch_percentage, user_percentage,
                is_active, is_default, transaction_types, user_id, branch_id,
                effective_date, end_date, notes, created_at, updated_at
         FROM commission_structures
         WHERE ($1::bool IS NULL OR is_active = $1)
           AND ($2::bool IS NULL OR is_default = $2)
           AND ($3::int  IS NULL OR user_id   = $3)
           AND ($4::int  IS NULL OR branch_id = $4)
           AND ($5::text IS NULL OR code ILIKE $5 OR name ILIKE $5)
         ORDER BY created_at DESC",
    )
    .bind(is_active)
    .bind(is_default)
    .bind(params.user_id)
    .bind(params.branch_id)
    .bind(&search)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = rows.iter().map(structure_to_json).collect();
    let count = data.len();
    Ok(Json(json!({ "success": true, "structures": data, "count": count })))
}

pub async fn create_structure(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let code = body["code"]
        .as_str()
        .ok_or(AppError::BadRequest("code is required".to_owned()))?
        .to_owned();
    let name = body["name"]
        .as_str()
        .ok_or(AppError::BadRequest("name is required".to_owned()))?
        .to_owned();

    let brokerage_pct: Decimal = body["brokerage_percentage"]
        .as_f64()
        .map(|v| Decimal::try_from(v).ok())
        .flatten()
        .ok_or(AppError::BadRequest(
            "brokerage_percentage is required".to_owned(),
        ))?;
    let branch_pct: Decimal = body["branch_percentage"]
        .as_f64()
        .map(|v| Decimal::try_from(v).ok())
        .flatten()
        .ok_or(AppError::BadRequest(
            "branch_percentage is required".to_owned(),
        ))?;
    let user_pct: Decimal = body["user_percentage"]
        .as_f64()
        .map(|v| Decimal::try_from(v).ok())
        .flatten()
        .ok_or(AppError::BadRequest(
            "user_percentage is required".to_owned(),
        ))?;

    // Validate sum = 100
    let sum = brokerage_pct + branch_pct + user_pct;
    if sum != Decimal::from(100) {
        return Err(AppError::BadRequest(format!(
            "Percentages must sum to 100, got {sum}"
        )));
    }

    // Check duplicate code
    let dup = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM commission_structures WHERE code = $1)",
    )
    .bind(&code)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if dup {
        return Err(AppError::Conflict(format!(
            "Structure with code '{code}' already exists"
        )));
    }

    let id: i32 = sqlx::query_scalar!(
        "INSERT INTO commission_structures
            (code, name, description, brokerage_percentage, branch_percentage, user_percentage,
             transaction_types, effective_date, end_date, user_id, branch_id,
             is_active, is_default, notes, created_by)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
         RETURNING id",
        code,
        name,
        body["description"].as_str(),
        brokerage_pct,
        branch_pct,
        user_pct,
        body["transaction_types"].as_str(),
        body["effective_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["end_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["user_id"].as_i64().map(|v| v as i32),
        body["branch_id"].as_i64().map(|v| v as i32),
        body["is_active"].as_bool().unwrap_or(true),
        body["is_default"].as_bool().unwrap_or(false),
        body["notes"].as_str(),
        user.id,
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_structure(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({
        "success": true,
        "structure": structure_to_json(&row),
        "message": "Commission structure created successfully",
    })))
}

pub async fn get_structure(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = fetch_structure(&state.db, id).await?.ok_or(AppError::NotFound)?;

    let total_calculations: i64 = sqlx::query_scalar!(
        "SELECT COUNT(*) FROM commission_calculations WHERE commission_structure_id = $1",
        id
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?
    .unwrap_or(0);

    let last_used: Option<NaiveDateTime> = sqlx::query_scalar(
        "SELECT MAX(calculated_at) FROM commission_calculations WHERE commission_structure_id = $1",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_commission: Option<Decimal> = sqlx::query_scalar(
        "SELECT SUM(total_commission) FROM commission_calculations WHERE commission_structure_id = $1",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "structure": structure_to_json(&row),
        "usage_stats": {
            "total_calculations": total_calculations,
            "last_used": last_used.map(|dt| dt.date().to_string()),
            "total_commission": total_commission.unwrap_or(Decimal::ZERO),
        },
    })))
}

pub async fn update_structure(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let exists =
        sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS(SELECT 1 FROM commission_structures WHERE id = $1)",
        )
        .bind(id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    // If any percentage provided, validate all three sum to 100
    if body.get("brokerage_percentage").is_some()
        || body.get("branch_percentage").is_some()
        || body.get("user_percentage").is_some()
    {
        let current = fetch_structure(&state.db, id).await?.ok_or(AppError::NotFound)?;
        let brok = body["brokerage_percentage"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok())
            .unwrap_or(current.brokerage_percentage);
        let branch = body["branch_percentage"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok())
            .unwrap_or(current.branch_percentage);
        let usr = body["user_percentage"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok())
            .unwrap_or(current.user_percentage);
        let sum = brok + branch + usr;
        if sum != Decimal::from(100) {
            return Err(AppError::BadRequest(format!(
                "Percentages must sum to 100, got {sum}"
            )));
        }
    }

    sqlx::query!(
        "UPDATE commission_structures SET
            name                 = COALESCE($1,  name),
            description          = COALESCE($2,  description),
            brokerage_percentage = COALESCE($3,  brokerage_percentage),
            branch_percentage    = COALESCE($4,  branch_percentage),
            user_percentage      = COALESCE($5,  user_percentage),
            transaction_types    = COALESCE($6,  transaction_types),
            effective_date       = COALESCE($7,  effective_date),
            end_date             = COALESCE($8,  end_date),
            is_active            = COALESCE($9,  is_active),
            is_default           = COALESCE($10, is_default),
            notes                = COALESCE($11, notes),
            updated_at           = NOW()
         WHERE id = $12",
        body["name"].as_str(),
        body["description"].as_str(),
        body["brokerage_percentage"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["branch_percentage"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["user_percentage"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["transaction_types"].as_str(),
        body["effective_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["end_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["is_active"].as_bool(),
        body["is_default"].as_bool(),
        body["notes"].as_str(),
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_structure(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({
        "success": true,
        "structure": structure_to_json(&row),
        "message": "Structure updated successfully",
    })))
}

pub async fn deactivate_structure(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let updated = sqlx::query!(
        "UPDATE commission_structures SET is_active = false, updated_at = NOW() WHERE id = $1",
        id
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Structure deactivated successfully" })))
}

pub async fn preview_calculation(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let structure_id = body["structure_id"]
        .as_i64()
        .ok_or(AppError::BadRequest("structure_id is required".to_owned()))? as i32;

    let structure = fetch_structure(&state.db, structure_id)
        .await?
        .ok_or(AppError::NotFound)?;

    let premium = body["premium"]
        .as_f64()
        .and_then(|v| Decimal::try_from(v).ok())
        .unwrap_or(Decimal::ZERO);
    let rate = body["commission_rate"]
        .as_f64()
        .and_then(|v| Decimal::try_from(v).ok())
        .unwrap_or(Decimal::ZERO);

    let total = premium * rate;
    let brok = total * (structure.brokerage_percentage / Decimal::from(100));
    let branch = total * (structure.branch_percentage / Decimal::from(100));
    let usr = total * (structure.user_percentage / Decimal::from(100));

    Ok(Json(json!({
        "success": true,
        "preview": {
            "premium": premium,
            "commission_rate": rate,
            "total_commission": total,
            "brokerage_amount": brok.round_dp(2),
            "branch_amount": branch.round_dp(2),
            "user_amount": usr.round_dp(2),
            "structure": structure_to_json(&structure),
        },
    })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// COMPANY AGREEMENT ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

const AGREEMENT_SELECT: &str = "
    SELECT cca.id, cca.insurance_company_id, cca.line_of_business_id,
           cca.label, cca.transaction_types, cca.commission_rate,
           cca.effective_date, cca.end_date, cca.priority, cca.notes,
           cca.created_at, cca.updated_at,
           ic.name AS company_name,
           pt.name AS lob_name
    FROM commission_company_agreements cca
    LEFT JOIN insurance_company ic ON ic.id = cca.insurance_company_id
    LEFT JOIN policy_type pt ON pt.id = cca.line_of_business_id
";

#[derive(Debug, Deserialize)]
pub struct AgreementListParams {
    pub insurance_company_id: Option<i32>,
    pub line_of_business_id: Option<i32>,
    pub is_active: Option<String>,
}

pub async fn list_agreements(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<AgreementListParams>,
) -> ApiResult<Json<Value>> {
    let today = Local::now().date_naive();
    let is_active = params.is_active.as_deref() == Some("true");

    let sql = if is_active {
        format!(
            "{AGREEMENT_SELECT}
             WHERE ($1::int IS NULL OR cca.insurance_company_id = $1)
               AND ($2::int IS NULL OR cca.line_of_business_id  = $2)
               AND cca.effective_date <= $3
               AND (cca.end_date IS NULL OR cca.end_date >= $3)
             ORDER BY cca.effective_date DESC"
        )
    } else {
        format!(
            "{AGREEMENT_SELECT}
             WHERE ($1::int IS NULL OR cca.insurance_company_id = $1)
               AND ($2::int IS NULL OR cca.line_of_business_id  = $2)
             ORDER BY cca.effective_date DESC"
        )
    };

    let rows = if is_active {
        sqlx::query_as::<_, CommissionAgreementRow>(&sql)
            .bind(params.insurance_company_id)
            .bind(params.line_of_business_id)
            .bind(today)
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?
    } else {
        sqlx::query_as::<_, CommissionAgreementRow>(&sql)
            .bind(params.insurance_company_id)
            .bind(params.line_of_business_id)
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?
    };

    let data: Vec<Value> = rows.iter().map(agreement_to_json).collect();
    let count = data.len();
    Ok(Json(json!({ "success": true, "agreements": data, "count": count })))
}

pub async fn create_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let insurance_company_id = body["insurance_company_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "insurance_company_id is required".to_owned(),
        ))? as i32;
    let line_of_business_id = body["line_of_business_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "line_of_business_id is required".to_owned(),
        ))? as i32;
    let commission_rate: Decimal = body["commission_rate"]
        .as_f64()
        .and_then(|v| Decimal::try_from(v).ok())
        .ok_or(AppError::BadRequest(
            "commission_rate is required".to_owned(),
        ))?;
    let effective_date: NaiveDate = body["effective_date"]
        .as_str()
        .and_then(|s| s.parse().ok())
        .ok_or(AppError::BadRequest(
            "effective_date is required (YYYY-MM-DD)".to_owned(),
        ))?;

    let id: i32 = sqlx::query_scalar!(
        "INSERT INTO commission_company_agreements
            (insurance_company_id, line_of_business_id, label, transaction_types,
             commission_rate, effective_date, end_date, priority, notes, created_by)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
         RETURNING id",
        insurance_company_id,
        line_of_business_id,
        body["label"].as_str(),
        body["transaction_types"].as_str(),
        commission_rate,
        effective_date,
        body["end_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["priority"].as_i64().map(|v| v as i32).unwrap_or(0),
        body["notes"].as_str(),
        user.id,
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_agreement(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({
        "success": true,
        "agreement": agreement_to_json(&row),
        "message": "Agreement created successfully",
    })))
}

pub async fn get_agreement(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = fetch_agreement(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({ "success": true, "agreement": agreement_to_json(&row) })))
}

pub async fn update_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let updated = sqlx::query!(
        "UPDATE commission_company_agreements SET
            commission_rate    = COALESCE($1, commission_rate),
            line_of_business_id = COALESCE($2, line_of_business_id),
            effective_date     = COALESCE($3, effective_date),
            end_date           = COALESCE($4, end_date),
            transaction_types  = COALESCE($5, transaction_types),
            priority           = COALESCE($6, priority),
            notes              = COALESCE($7, notes),
            label              = COALESCE($8, label),
            updated_at         = NOW()
         WHERE id = $9",
        body["commission_rate"]
            .as_f64()
            .and_then(|v| Decimal::try_from(v).ok()),
        body["line_of_business_id"].as_i64().map(|v| v as i32),
        body["effective_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        // end_date: explicit null clears it
        body["end_date"]
            .as_str()
            .and_then(|s| s.parse::<NaiveDate>().ok()),
        body["transaction_types"].as_str(),
        body["priority"].as_i64().map(|v| v as i32),
        body["notes"].as_str(),
        body["label"].as_str(),
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    let row = fetch_agreement(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({
        "success": true,
        "agreement": agreement_to_json(&row),
        "message": "Agreement updated successfully",
    })))
}

pub async fn delete_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Clear FK references before deleting (matches Python behaviour)
    sqlx::query!(
        "UPDATE policy SET commission_agreement_id = NULL WHERE commission_agreement_id = $1",
        id
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    sqlx::query!(
        "UPDATE policy_event SET commission_agreement_id = NULL WHERE commission_agreement_id = $1",
        id
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let deleted = sqlx::query!(
        "DELETE FROM commission_company_agreements WHERE id = $1",
        id
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Agreement deleted" })))
}

pub async fn end_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let end_date: NaiveDate = body["end_date"]
        .as_str()
        .and_then(|s| s.parse().ok())
        .ok_or(AppError::BadRequest("end_date is required".to_owned()))?;

    let updated = sqlx::query!(
        "UPDATE commission_company_agreements SET
            end_date   = $1,
            notes      = COALESCE($2, notes),
            updated_at = NOW()
         WHERE id = $3",
        end_date,
        body["notes"].as_str(),
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    let row = fetch_agreement(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({
        "success": true,
        "agreement": agreement_to_json(&row),
        "message": "Agreement ended successfully",
    })))
}

pub async fn check_conflicts(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let insurance_company_id = body["insurance_company_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "insurance_company_id is required".to_owned(),
        ))? as i32;
    let line_of_business_id = body["line_of_business_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "line_of_business_id is required".to_owned(),
        ))? as i32;
    let effective_date: NaiveDate = body["effective_date"]
        .as_str()
        .and_then(|s| s.parse().ok())
        .ok_or(AppError::BadRequest("effective_date is required".to_owned()))?;
    let end_date: Option<NaiveDate> = body["end_date"].as_str().and_then(|s| s.parse().ok());
    let exclude_id: Option<i32> = body["exclude_agreement_id"].as_i64().map(|v| v as i32);
    // transaction_types overlap check: if provided, check for NULL or overlap
    let tx_types: Option<String> = body["transaction_types"]
        .as_str()
        .map(|s| s.to_owned());

    let conflicts = sqlx::query_as::<_, CommissionAgreementRow>(
        &format!("{AGREEMENT_SELECT}
         WHERE cca.insurance_company_id = $1
           AND cca.line_of_business_id  = $2
           AND ($3::int IS NULL OR cca.id != $3)
           AND cca.effective_date <= COALESCE($4, '9999-12-31'::date)
           AND (cca.end_date IS NULL OR cca.end_date >= $5)
         ORDER BY cca.priority DESC, cca.effective_date DESC"),
    )
    .bind(insurance_company_id)
    .bind(line_of_business_id)
    .bind(exclude_id)
    .bind(end_date.unwrap_or(NaiveDate::from_ymd_opt(9999, 12, 31).unwrap()))
    .bind(effective_date)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    // If tx_types provided, filter to overlapping transaction types
    let conflicts: Vec<&CommissionAgreementRow> = if let Some(ref tx) = tx_types {
        let req_types: Vec<&str> = tx.split(',').map(|s| s.trim()).collect();
        conflicts
            .iter()
            .filter(|c| {
                // NULL on existing means applies to all → always conflicts
                c.transaction_types.is_none() || {
                    let existing: Vec<&str> = c
                        .transaction_types
                        .as_deref()
                        .unwrap_or("")
                        .split(',')
                        .map(|s| s.trim())
                        .collect();
                    req_types.iter().any(|t| existing.contains(t))
                }
            })
            .collect()
    } else {
        conflicts.iter().collect()
    };

    let has_conflicts = !conflicts.is_empty();
    let conflict_json: Vec<Value> = conflicts.iter().map(|c| agreement_to_json(c)).collect();

    Ok(Json(json!({
        "success": true,
        "has_conflicts": has_conflicts,
        "conflicts": conflict_json,
    })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// COMMISSION CALCULATION ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

pub async fn calculate_commission(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let policy_event_id = body["policy_event_id"]
        .as_i64()
        .ok_or(AppError::BadRequest(
            "policy_event_id is required".to_owned(),
        ))? as i32;
    let user_id_override: Option<i32> = body["user_id"].as_i64().map(|v| v as i32);
    let calc_user = user_id_override.unwrap_or(user.id);

    let event = fetch_event_for_calc(&state.db, policy_event_id).await?;
    let calc = do_calculate(&state.db, &event, Some(calc_user)).await?;

    Ok(Json(json!({
        "success": true,
        "calculation": calculation_to_json(&calc),
        "message": "Commission calculated successfully",
    })))
}

pub async fn recalculate_commissions(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let start_date: NaiveDate = body["start_date"]
        .as_str()
        .and_then(|s| s.parse().ok())
        .ok_or(AppError::BadRequest(
            "start_date is required (YYYY-MM-DD)".to_owned(),
        ))?;
    let end_date: NaiveDate = body["end_date"]
        .as_str()
        .and_then(|s| s.parse().ok())
        .ok_or(AppError::BadRequest(
            "end_date is required (YYYY-MM-DD)".to_owned(),
        ))?;
    let filter_user: Option<i32> = body["user_id"].as_i64().map(|v| v as i32);
    let filter_branch: Option<i32> = body["branch_id"].as_i64().map(|v| v as i32);
    let force = body["force"].as_bool().unwrap_or(false);

    let events = sqlx::query_as::<_, PolicyEventForCalc>(
        "SELECT pe.id, pe.policy_id, pe.premium, pe.commission_rate, pe.transaction_type,
                pe.transaction_date, pe.start_date, pe.line_of_business_id AS event_lob_id,
                pe.insurance_company_id AS event_ic_id, pe.commission_agreement_id,
                pe.commission_calculation_id, pe.branch_id AS event_branch_id,
                pe.writing_user_id AS event_writing_user_id,
                p.branch_id         AS policy_branch_id,
                p.writing_user_id   AS policy_writing_user_id,
                p.servicing_user_id AS policy_servicing_user_id,
                p.commission_agreement_id AS policy_commission_agreement_id,
                p.insurance_company_id    AS policy_ic_id,
                p.line_of_business_id     AS policy_lob_id,
                p.is_renewal, p.term_type
         FROM policy_event pe
         INNER JOIN policy p ON p.id = pe.policy_id
         WHERE pe.deleted_at IS NULL
           AND pe.transaction_date >= $1
           AND pe.transaction_date <= $2
           AND ($3::int IS NULL OR p.writing_user_id = $3)
           AND ($4::int IS NULL OR p.branch_id = $4)",
    )
    .bind(start_date)
    .bind(end_date)
    .bind(filter_user)
    .bind(filter_branch)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut succeeded = 0i32;
    let mut failed = 0i32;
    let mut skipped = 0i32;
    let mut errors: Vec<Value> = Vec::new();

    for event in &events {
        if !force && event.commission_calculation_id.is_some() {
            skipped += 1;
            continue;
        }
        match do_calculate(&state.db, event, Some(user.id)).await {
            Ok(_) => succeeded += 1,
            Err(e) => {
                failed += 1;
                errors.push(json!({ "event_id": event.id, "error": e.to_string() }));
            }
        }
    }

    Ok(Json(json!({
        "success": true,
        "results": {
            "success": succeeded,
            "failed": failed,
            "skipped": skipped,
            "errors": errors,
        },
        "message": format!("Recalculation complete: {succeeded} succeeded, {failed} failed, {skipped} skipped"),
    })))
}

pub async fn get_calculation(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = sqlx::query_as::<_, CommissionCalculationRow>(
        "SELECT id, policy_event_id, policy_id, commission_structure_id,
                premium, commission_rate, total_commission,
                brokerage_amount, branch_amount, user_amount,
                override_reason, calculated_at, calculated_by, notes
         FROM commission_calculations WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(json!({ "success": true, "calculation": calculation_to_json(&row) })))
}

pub async fn get_user_commissions(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(uid): Path<i32>,
    Query(params): Query<std::collections::HashMap<String, String>>,
) -> ApiResult<Json<Value>> {
    let start = params.get("start_date").and_then(|s| s.parse::<NaiveDate>().ok());
    let end = params.get("end_date").and_then(|s| s.parse::<NaiveDate>().ok());

    let rows = sqlx::query_as::<_, CommissionCalculationRow>(
        "SELECT id, policy_event_id, policy_id, commission_structure_id,
                premium, commission_rate, total_commission,
                brokerage_amount, branch_amount, user_amount,
                override_reason, calculated_at, calculated_by, notes
         FROM commission_calculations
         WHERE calculated_by = $1
           AND ($2::date IS NULL OR calculated_at::date >= $2)
           AND ($3::date IS NULL OR calculated_at::date <= $3)
         ORDER BY calculated_at DESC",
    )
    .bind(uid)
    .bind(start)
    .bind(end)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_premium: Decimal = rows.iter().map(|c| c.premium).sum();
    let total_commission: Decimal = rows.iter().map(|c| c.total_commission).sum();
    let total_agent_share: Decimal = rows.iter().map(|c| c.user_amount).sum();

    let data: Vec<Value> = rows.iter().map(calculation_to_json).collect();
    Ok(Json(json!({
        "success": true,
        "user_id": uid,
        "calculations": data,
        "summary": {
            "total_policies": rows.len(),
            "total_premium": total_premium,
            "total_commission": total_commission,
            "total_agent_share": total_agent_share,
        },
    })))
}

pub async fn get_branch_commissions(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(bid): Path<i32>,
    Query(params): Query<std::collections::HashMap<String, String>>,
) -> ApiResult<Json<Value>> {
    let period = params
        .get("period")
        .cloned()
        .unwrap_or_else(|| Local::now().format("%Y-%m").to_string());

    let rows = sqlx::query_as::<_, CommissionCalculationRow>(
        "SELECT cc.id, cc.policy_event_id, cc.policy_id, cc.commission_structure_id,
                cc.premium, cc.commission_rate, cc.total_commission,
                cc.brokerage_amount, cc.branch_amount, cc.user_amount,
                cc.override_reason, cc.calculated_at, cc.calculated_by, cc.notes
         FROM commission_calculations cc
         INNER JOIN policy_event pe ON pe.id = cc.policy_event_id
         INNER JOIN policy p ON p.id = pe.policy_id
         WHERE p.branch_id = $1
           AND pe.statement_month = $2",
    )
    .bind(bid)
    .bind(&period)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_premium: Decimal = rows.iter().map(|c| c.premium).sum();
    let total_commission: Decimal = rows.iter().map(|c| c.total_commission).sum();
    let brokerage_share: Decimal = rows.iter().map(|c| c.brokerage_amount).sum();
    let branch_share: Decimal = rows.iter().map(|c| c.branch_amount).sum();
    let agents_share: Decimal = rows.iter().map(|c| c.user_amount).sum();

    let data: Vec<Value> = rows.iter().map(calculation_to_json).collect();
    Ok(Json(json!({
        "success": true,
        "branch_id": bid,
        "period": period,
        "calculations": data,
        "summary": {
            "total_policies": rows.len(),
            "total_premium": total_premium,
            "total_commission": total_commission,
            "brokerage_share": brokerage_share,
            "branch_share": branch_share,
            "agents_share": agents_share,
        },
    })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// CALCULATION ENGINE (inlined from commission_calculator.py)
// ═══════════════════════════════════════════════════════════════════════════════

#[derive(Debug, sqlx::FromRow)]
struct PolicyEventForCalc {
    id: i32,
    policy_id: i32,
    premium: Option<Decimal>,
    commission_rate: Option<Decimal>,
    transaction_type: Option<String>,
    transaction_date: Option<NaiveDate>,
    start_date: Option<NaiveDate>,
    // event-level overrides
    event_lob_id: Option<i32>,
    event_ic_id: Option<i32>,
    commission_agreement_id: Option<i32>,
    commission_calculation_id: Option<i32>,
    event_branch_id: Option<i32>,
    event_writing_user_id: Option<i32>,
    // from policy join
    policy_branch_id: Option<i32>,
    policy_writing_user_id: Option<i32>,
    policy_servicing_user_id: Option<i32>,
    policy_commission_agreement_id: Option<i32>,
    policy_ic_id: Option<i32>,
    policy_lob_id: Option<i32>,
    is_renewal: Option<bool>,
    term_type: Option<String>,
}

struct StructureForCalc {
    id: Option<i32>,
    code: String,
    brokerage_percentage: Decimal,
    branch_percentage: Decimal,
    user_percentage: Decimal,
}

async fn fetch_event_for_calc(
    db: &sqlx::PgPool,
    event_id: i32,
) -> Result<PolicyEventForCalc, AppError> {
    sqlx::query_as::<_, PolicyEventForCalc>(
        "SELECT pe.id, pe.policy_id, pe.premium, pe.commission_rate, pe.transaction_type,
                pe.transaction_date, pe.start_date,
                pe.line_of_business_id AS event_lob_id,
                pe.insurance_company_id AS event_ic_id,
                pe.commission_agreement_id, pe.commission_calculation_id,
                pe.branch_id AS event_branch_id,
                pe.writing_user_id AS event_writing_user_id,
                p.branch_id         AS policy_branch_id,
                p.writing_user_id   AS policy_writing_user_id,
                p.servicing_user_id AS policy_servicing_user_id,
                p.commission_agreement_id AS policy_commission_agreement_id,
                p.insurance_company_id    AS policy_ic_id,
                p.line_of_business_id     AS policy_lob_id,
                p.is_renewal, p.term_type
         FROM policy_event pe
         INNER JOIN policy p ON p.id = pe.policy_id
         WHERE pe.id = $1 AND pe.deleted_at IS NULL",
    )
    .bind(event_id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)
}

async fn find_commission_rate(
    db: &sqlx::PgPool,
    ic_id: Option<i32>,
    lob_id: Option<i32>,
    tx_type: &str,
    date: NaiveDate,
    explicit_agreement_id: Option<i32>,
) -> Result<Decimal, AppError> {
    // Priority 0: explicit agreement
    if let Some(aid) = explicit_agreement_id {
        let rate: Option<Decimal> = sqlx::query_scalar(
            "SELECT commission_rate FROM commission_company_agreements WHERE id = $1",
        )
        .bind(aid)
        .fetch_optional(db)
        .await
        .map_err(AppError::Database)?;
        if let Some(r) = rate {
            return Ok(r);
        }
    }

    // Priority 1: auto-matched by company + lob + date + type
    if let (Some(ic), Some(lob)) = (ic_id, lob_id) {
        let tx_pattern = format!("%{tx_type}%");
        let rate: Option<Decimal> = sqlx::query_scalar(
            "SELECT commission_rate
             FROM commission_company_agreements
             WHERE insurance_company_id = $1
               AND line_of_business_id  = $2
               AND effective_date <= $3
               AND (end_date IS NULL OR end_date >= $3)
               AND (transaction_types IS NULL
                    OR transaction_types LIKE $4)
             ORDER BY priority DESC, effective_date DESC
             LIMIT 1",
        )
        .bind(ic)
        .bind(lob)
        .bind(date)
        .bind(&tx_pattern)
        .fetch_optional(db)
        .await
        .map_err(AppError::Database)?;

        if let Some(r) = rate {
            return Ok(r);
        }
    }

    Err(AppError::BadRequest(format!(
        "No active commission agreement found for company_id={ic_id:?}, \
         lob_id={lob_id:?}, type={tx_type}, date={date}. \
         Configure one in Admin → Commissions → Company Agreements."
    )))
}

async fn find_structure(
    db: &sqlx::PgPool,
    user_id: Option<i32>,
    branch_id: Option<i32>,
    tx_type: &str,
    date: NaiveDate,
) -> Result<StructureForCalc, AppError> {
    let tx_pattern = format!("%{tx_type}%");

    // Resolve branch_id from UCA if not provided
    let resolved_branch_id = match branch_id {
        Some(b) => Some(b),
        None => {
            if let Some(uid) = user_id {
                sqlx::query_scalar::<_, i32>(
                    "SELECT branch_id FROM user_commission_agreements
                     WHERE user_id = $1 AND is_active = true
                     ORDER BY id DESC LIMIT 1",
                )
                .bind(uid)
                .fetch_optional(db)
                .await
                .map_err(AppError::Database)?
            } else {
                None
            }
        }
    };

    // Priority 0: BBA + UCA synthetic structure
    if let Some(br_id) = resolved_branch_id {
        let bk_id: Option<i32> =
            sqlx::query_scalar::<_, Option<i32>>(
                "SELECT brokerage_id FROM branches WHERE id = $1",
            )
            .bind(br_id)
            .fetch_optional(db)
            .await
            .map_err(AppError::Database)?
            .flatten();

        if let Some(bk) = bk_id {
            // Try tx_type, then NBS, then RWL fallback
            let mut bba_pct: Option<Decimal> = None;
            for try_type in &[tx_type, "NBS", "RWL"] {
                let pct: Option<Decimal> = sqlx::query_scalar(
                    "SELECT brokerage_percentage FROM brokerage_branch_agreements
                     WHERE brokerage_id = $1 AND branch_id = $2
                       AND transaction_type = $3 AND is_active = true
                       AND (effective_date IS NULL OR effective_date <= $4)
                       AND (end_date IS NULL OR end_date >= $4)
                     ORDER BY effective_date DESC NULLS LAST LIMIT 1",
                )
                .bind(bk)
                .bind(br_id)
                .bind(*try_type)
                .bind(date)
                .fetch_optional(db)
                .await
                .map_err(AppError::Database)?;
                if pct.is_some() {
                    bba_pct = pct;
                    break;
                }
            }

            if let Some(brokerage_pct) = bba_pct {
                let mut user_pct = Decimal::ZERO;
                if let Some(uid) = user_id {
                    for try_type in &[tx_type, "NBS", "RWL"] {
                        let pct: Option<Decimal> = sqlx::query_scalar(
                            "SELECT user_percentage FROM user_commission_agreements
                             WHERE user_id = $1 AND branch_id = $2
                               AND transaction_type = $3 AND is_active = true
                               AND (effective_date IS NULL OR effective_date <= $4)
                               AND (end_date IS NULL OR end_date >= $4)
                             ORDER BY effective_date DESC NULLS LAST LIMIT 1",
                        )
                        .bind(uid)
                        .bind(br_id)
                        .bind(*try_type)
                        .bind(date)
                        .fetch_optional(db)
                        .await
                        .map_err(AppError::Database)?;
                        if pct.is_some() {
                            user_pct = pct.unwrap();
                            break;
                        }
                    }
                }

                let branch_pct = Decimal::from(100) - brokerage_pct - user_pct;
                return Ok(StructureForCalc {
                    id: None,
                    code: "DYNAMIC".to_owned(),
                    brokerage_percentage: brokerage_pct,
                    branch_percentage: branch_pct,
                    user_percentage: user_pct,
                });
            }
        }
    }

    // Priority 1: user-specific CommissionStructure
    if let Some(uid) = user_id {
        #[derive(sqlx::FromRow)]
        struct SplitRow {
            id: i32,
            code: String,
            brokerage_percentage: Decimal,
            branch_percentage: Decimal,
            user_percentage: Decimal,
        }
        let row: Option<SplitRow> = sqlx::query_as(
            "SELECT id, code, brokerage_percentage, branch_percentage, user_percentage
             FROM commission_structures
             WHERE user_id = $1 AND is_active = true
               AND (effective_date IS NULL OR effective_date <= $2)
               AND (end_date IS NULL OR end_date >= $2)
               AND (transaction_types IS NULL OR transaction_types = ''
                    OR transaction_types LIKE $3)
             ORDER BY effective_date DESC NULLS LAST LIMIT 1",
        )
        .bind(uid)
        .bind(date)
        .bind(&tx_pattern)
        .fetch_optional(db)
        .await
        .map_err(AppError::Database)?;

        if let Some(r) = row {
            return Ok(StructureForCalc {
                id: Some(r.id),
                code: r.code,
                brokerage_percentage: r.brokerage_percentage,
                branch_percentage: r.branch_percentage,
                user_percentage: r.user_percentage,
            });
        }
    }

    // Priority 2: branch-specific CommissionStructure
    if let Some(br_id) = resolved_branch_id {
        // Check if branch has a linked structure_id first
        let linked_id: Option<i32> = sqlx::query_scalar!(
            "SELECT commission_structure_id FROM branches WHERE id = $1",
            br_id
        )
        .fetch_optional(db)
        .await
        .map_err(AppError::Database)?
        .flatten();

        if let Some(linked) = linked_id {
            #[derive(sqlx::FromRow)]
            struct SplitRow {
                id: i32,
                code: String,
                brokerage_percentage: Decimal,
                branch_percentage: Decimal,
                user_percentage: Decimal,
                is_active: bool,
                effective_date: Option<NaiveDate>,
                end_date: Option<NaiveDate>,
                transaction_types: Option<String>,
            }
            let row: Option<SplitRow> = sqlx::query_as(
                "SELECT id, code, brokerage_percentage, branch_percentage, user_percentage,
                        is_active, effective_date, end_date, transaction_types
                 FROM commission_structures WHERE id = $1 AND is_active = true",
            )
            .bind(linked)
            .fetch_optional(db)
            .await
            .map_err(AppError::Database)?;

            if let Some(r) = row {
                // Check applicability
                let types_ok = r.transaction_types.as_deref().is_none_or(|tt| {
                    tt.is_empty() || tt.split(',').any(|t| t.trim() == tx_type)
                });
                let date_ok = r.effective_date.is_none_or(|d| d <= date)
                    && r.end_date.is_none_or(|d| d >= date);

                if types_ok && date_ok {
                    return Ok(StructureForCalc {
                        id: Some(r.id),
                        code: r.code,
                        brokerage_percentage: r.brokerage_percentage,
                        branch_percentage: r.branch_percentage,
                        user_percentage: r.user_percentage,
                    });
                }
            }
        }

        // Fallback: query for branch-specific structures
        #[derive(sqlx::FromRow)]
        struct SplitRow2 {
            id: i32,
            code: String,
            brokerage_percentage: Decimal,
            branch_percentage: Decimal,
            user_percentage: Decimal,
        }
        let row: Option<SplitRow2> = sqlx::query_as(
            "SELECT id, code, brokerage_percentage, branch_percentage, user_percentage
             FROM commission_structures
             WHERE branch_id = $1 AND is_active = true
               AND (effective_date IS NULL OR effective_date <= $2)
               AND (end_date IS NULL OR end_date >= $2)
               AND (transaction_types IS NULL OR transaction_types = ''
                    OR transaction_types LIKE $3)
             ORDER BY effective_date DESC NULLS LAST LIMIT 1",
        )
        .bind(br_id)
        .bind(date)
        .bind(&tx_pattern)
        .fetch_optional(db)
        .await
        .map_err(AppError::Database)?;

        if let Some(r) = row {
            return Ok(StructureForCalc {
                id: Some(r.id),
                code: r.code,
                brokerage_percentage: r.brokerage_percentage,
                branch_percentage: r.branch_percentage,
                user_percentage: r.user_percentage,
            });
        }
    }

    // Priority 3: default CommissionStructure
    #[derive(sqlx::FromRow)]
    struct SplitRow3 {
        id: i32,
        code: String,
        brokerage_percentage: Decimal,
        branch_percentage: Decimal,
        user_percentage: Decimal,
    }
    let row: Option<SplitRow3> = sqlx::query_as(
        "SELECT id, code, brokerage_percentage, branch_percentage, user_percentage
         FROM commission_structures
         WHERE is_default = true AND is_active = true
         ORDER BY effective_date DESC NULLS LAST LIMIT 1",
    )
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)?;

    row.map(|r| StructureForCalc {
        id: Some(r.id),
        code: r.code,
        brokerage_percentage: r.brokerage_percentage,
        branch_percentage: r.branch_percentage,
        user_percentage: r.user_percentage,
    })
    .ok_or_else(|| {
        AppError::BadRequest(
            "No applicable commission structure found. \
             Create a default structure or ensure existing structures are active."
                .to_owned(),
        )
    })
}

async fn do_calculate(
    db: &sqlx::PgPool,
    event: &PolicyEventForCalc,
    user_id_override: Option<i32>,
) -> Result<CommissionCalculationRow, AppError> {
    // Determine user_id: override > event.writing_user > policy.writing_user > policy.servicing_user
    let user_id = user_id_override
        .or(event.event_writing_user_id)
        .or(event.policy_writing_user_id)
        .or(event.policy_servicing_user_id);

    // Determine branch_id
    let branch_id = event.event_branch_id.or(event.policy_branch_id);

    // Determine transaction_date
    let today = Local::now().date_naive();
    let tx_date = event.transaction_date.or(event.start_date).unwrap_or(today);

    // Determine effective transaction type for structure lookup
    const ORIGIN_TYPES: &[&str] = &["NBS", "RWL", "REW"];
    let tx_type = event.transaction_type.as_deref().unwrap_or("NBS");
    let policy_term = event
        .term_type
        .as_deref()
        .unwrap_or(if event.is_renewal.unwrap_or(false) {
            "RWL"
        } else {
            "NBS"
        });
    let origin_tx_type = if ORIGIN_TYPES.contains(&tx_type) {
        tx_type
    } else {
        policy_term
    };

    // Determine insurance_company_id and lob_id (event overrides policy)
    let ic_id = event.event_ic_id.or(event.policy_ic_id);
    let lob_id = event.event_lob_id.or(event.policy_lob_id);

    // Explicit agreement: event-level takes precedence over policy-level
    let explicit_agreement_id = event
        .commission_agreement_id
        .or(event.policy_commission_agreement_id);

    // 1. Get commission rate
    let commission_rate =
        find_commission_rate(db, ic_id, lob_id, tx_type, tx_date, explicit_agreement_id).await?;

    // 2. Calculate total commission
    let premium = event.premium.unwrap_or(Decimal::ZERO);
    let total_commission = premium * commission_rate;

    // 3. Find structure
    let structure = find_structure(db, user_id, branch_id, origin_tx_type, tx_date).await?;

    // 4. Apply split
    let brokerage_amount =
        (total_commission * (structure.brokerage_percentage / Decimal::from(100))).round_dp(4);
    let branch_amount =
        (total_commission * (structure.branch_percentage / Decimal::from(100))).round_dp(4);
    let user_amount =
        (total_commission * (structure.user_percentage / Decimal::from(100))).round_dp(4);

    let notes = if structure.id.is_none() {
        format!(
            "Dynamic agreements (brok={:.2}% branch={:.2}% user={:.2}%)",
            structure.brokerage_percentage, structure.branch_percentage, structure.user_percentage
        )
    } else {
        format!("Structure: {}", structure.code)
    };

    // 5. Insert CommissionCalculation
    let calc_id: i32 = sqlx::query_scalar!(
        "INSERT INTO commission_calculations
            (policy_event_id, policy_id, commission_structure_id,
             premium, commission_rate, total_commission,
             brokerage_amount, branch_amount, user_amount,
             calculated_at, calculated_by, notes)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9, NOW(),$10,$11)
         RETURNING id",
        event.id,
        event.policy_id,
        structure.id,
        premium,
        commission_rate,
        total_commission,
        brokerage_amount,
        branch_amount,
        user_amount,
        user_id,
        notes,
    )
    .fetch_one(db)
    .await
    .map_err(AppError::Database)?;

    // 6. Update policy_event
    sqlx::query!(
        "UPDATE policy_event SET
            actual_commission         = $1,
            commission_calculation_id = $2,
            processed_by_user_id      = $3,
            commission_agreement_id   = COALESCE(commission_agreement_id, $4)
         WHERE id = $5",
        user_amount,
        calc_id,
        user_id,
        explicit_agreement_id,
        event.id,
    )
    .execute(db)
    .await
    .map_err(AppError::Database)?;

    // Return the calculation row
    sqlx::query_as::<_, CommissionCalculationRow>(
        "SELECT id, policy_event_id, policy_id, commission_structure_id,
                premium, commission_rate, total_commission,
                brokerage_amount, branch_amount, user_amount,
                override_reason, calculated_at, calculated_by, notes
         FROM commission_calculations WHERE id = $1",
    )
    .bind(calc_id)
    .fetch_one(db)
    .await
    .map_err(AppError::Database)
}

// ─── Private helpers ──────────────────────────────────────────────────────────

async fn fetch_structure(
    db: &sqlx::PgPool,
    id: i32,
) -> Result<Option<CommissionStructureRow>, AppError> {
    sqlx::query_as::<_, CommissionStructureRow>(
        "SELECT id, name, code, description,
                brokerage_percentage, branch_percentage, user_percentage,
                is_active, is_default, transaction_types, user_id, branch_id,
                effective_date, end_date, notes, created_at, updated_at
         FROM commission_structures WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)
}

async fn fetch_agreement(
    db: &sqlx::PgPool,
    id: i32,
) -> Result<Option<CommissionAgreementRow>, AppError> {
    sqlx::query_as::<_, CommissionAgreementRow>(
        &format!("{AGREEMENT_SELECT} WHERE cca.id = $1"),
    )
    .bind(id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)
}
