use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post},
};
use chrono::{NaiveDate, NaiveDateTime};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use serde_json::json;
use sqlx::postgres::Postgres;
use sqlx::QueryBuilder;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/policies", get(list_policies).post(create_policy))
        .route(
            "/api/policies/{id}",
            get(get_policy).put(update_policy).delete(delete_policy),
        )
        .route("/api/policies/{id}/issue", post(issue_policy))
        .route("/api/policies/{id}/actions", post(perform_policy_action))
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct PolicyRow {
    pub id: i32,
    pub client_customer_code: String,
    pub policy_number: String,
    pub line_of_business_id: Option<i32>,
    pub start_date: NaiveDate,
    pub expiry_date: Option<NaiveDate>,
    pub is_renewal: Option<bool>,
    pub term_type: Option<String>,
    pub premium: Option<Decimal>,
    pub latest_premium: Option<Decimal>,
    pub is_active: Option<bool>,
    pub commission_rate: Option<Decimal>,
    pub billing_type: Option<String>,
    pub last_statement_date: Option<NaiveDate>,
    pub policy_status: Option<String>,
    pub cancellation_date: Option<NaiveDate>,
    pub issued_at: Option<NaiveDateTime>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
    #[serde(rename = "version")]
    #[sqlx(rename = "_version")]
    pub version: i32,
    pub insurance_company_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
    pub servicing_user_id: Option<i32>,
    pub commission_agreement_id: Option<i32>,
    pub actual_commission: Option<Decimal>,
}

const POLICY_SELECT: &str =
    "SELECT id, client_customer_code, policy_number, line_of_business_id,
            start_date, expiry_date, is_renewal, term_type,
            premium, latest_premium, is_active, commission_rate, billing_type,
            last_statement_date, policy_status, cancellation_date, issued_at,
            created_at, updated_at, _version,
            insurance_company_id, branch_id, writing_user_id, servicing_user_id,
            commission_agreement_id, actual_commission
     FROM policy";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize, Default)]
pub struct ListPoliciesParams {
    pub page: Option<i64>,
    pub limit: Option<i64>,
    pub sort: Option<String>,
    pub order: Option<String>,
    pub customer_code: Option<String>,
    pub insurance_company_id: Option<i32>,
    pub line_of_business_id: Option<i32>,
    pub is_active: Option<bool>,
    pub policy_status: Option<String>,
    #[serde(rename = "filter[client_customer_code_eq]")]
    pub filter_customer_code_eq: Option<String>,
    #[serde(rename = "filter[is_active_eq]")]
    pub filter_is_active_eq: Option<String>,
    #[serde(rename = "filter[insurance_company_id_eq]")]
    pub filter_insurance_company_id_eq: Option<String>,
    #[serde(rename = "filter[line_of_business_id_eq]")]
    pub filter_lob_id_eq: Option<String>,
    #[serde(rename = "filter[policy_status_eq]")]
    pub filter_policy_status_eq: Option<String>,
}

// ─── GET /api/policies ────────────────────────────────────────────────────────

pub async fn list_policies(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListPoliciesParams>,
) -> ApiResult<impl IntoResponse> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.limit.unwrap_or(50).min(500).max(1);
    let offset = (page - 1) * per_page;

    let sort_col = match params.sort.as_deref().unwrap_or("policy_number") {
        "start_date"    => "start_date",
        "expiry_date"   => "expiry_date",
        "created_at"    => "created_at",
        "premium"       => "premium",
        _               => "policy_number",
    };
    let sort_dir = if params.order.as_deref() == Some("desc") { "DESC" } else { "ASC" };

    let mut cnt: QueryBuilder<Postgres> = QueryBuilder::new("SELECT COUNT(*) FROM policy");
    push_policy_where(&mut cnt, &params);

    let total: i64 = cnt
        .build_query_scalar()
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new(POLICY_SELECT);
    push_policy_where(&mut qb, &params);
    qb.push(format!(" ORDER BY {} {} NULLS LAST", sort_col, sort_dir));
    qb.push(" LIMIT ").push_bind(per_page);
    qb.push(" OFFSET ").push_bind(offset);

    let rows = qb
        .build_query_as::<PolicyRow>()
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let pages = (total as f64 / per_page as f64).ceil() as i64;
    let use_pagination = params.page.is_some() || params.limit.is_some();

    if use_pagination {
        Ok(Json(json!({
            "data":     rows,
            "total":    total,
            "page":     page,
            "per_page": per_page,
            "pages":    pages,
        })))
    } else {
        Ok(Json(json!({ "data": rows, "total": total })))
    }
}

fn push_policy_where(qb: &mut QueryBuilder<Postgres>, params: &ListPoliciesParams) {
    let mut has_where = false;

    macro_rules! push_cond {
        ($cond:expr) => {
            if !has_where { qb.push(" WHERE "); has_where = true; } else { qb.push(" AND "); }
            $cond
        };
    }

    // Simple customer_code param (backwards compat)
    let cc = params.customer_code.as_deref()
        .or(params.filter_customer_code_eq.as_deref());
    if let Some(v) = cc {
        push_cond!(qb.push("client_customer_code = ").push_bind(v.to_string()));
    }

    if let Some(id) = params.insurance_company_id
        .or(params.filter_insurance_company_id_eq.as_deref()
            .and_then(|s| s.parse::<i32>().ok())) {
        push_cond!(qb.push("insurance_company_id = ").push_bind(id));
    }

    if let Some(id) = params.line_of_business_id
        .or(params.filter_lob_id_eq.as_deref()
            .and_then(|s| s.parse::<i32>().ok())) {
        push_cond!(qb.push("line_of_business_id = ").push_bind(id));
    }

    let active_opt = params.is_active
        .or_else(|| params.filter_is_active_eq.as_deref().map(|s| s == "true"));
    if let Some(v) = active_opt {
        push_cond!(qb.push("is_active = ").push_bind(v));
    }

    let status = params.policy_status.as_deref()
        .or(params.filter_policy_status_eq.as_deref());
    if let Some(v) = status {
        push_cond!(qb.push("policy_status = ").push_bind(v.to_string()));
    }
}

// ─── GET /api/policies/:id ───────────────────────────────────────────────────

pub async fn get_policy(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let row = sqlx::query_as::<_, PolicyRow>(
        &format!("{} WHERE id = $1", POLICY_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/policies ───────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreatePolicyBody {
    pub client_customer_code: String,
    pub policy_number: String,
    pub line_of_business_id: Option<i32>,
    pub start_date: NaiveDate,
    pub expiry_date: Option<NaiveDate>,
    pub is_renewal: Option<bool>,
    pub term_type: Option<String>,
    pub premium: Option<Decimal>,
    pub latest_premium: Option<Decimal>,
    pub is_active: Option<bool>,
    pub commission_rate: Option<Decimal>,
    pub billing_type: Option<String>,
    pub policy_status: Option<String>,
    pub insurance_company_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
    pub servicing_user_id: Option<i32>,
    pub commission_agreement_id: Option<i32>,
}

pub async fn create_policy(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<CreatePolicyBody>,
) -> ApiResult<impl IntoResponse> {
    // Resolve branch/writing_user from auth user when not provided
    let writing_user_id = body.writing_user_id.or(Some(user.id));
    let branch_id = body.branch_id.or(user.branch_id);

    let row = sqlx::query_as::<_, PolicyRow>(
        &format!("{} WHERE id = $1", POLICY_SELECT),
    )
    .bind(
        sqlx::query_scalar::<_, i32>(
            "INSERT INTO policy
             (client_customer_code, policy_number, line_of_business_id,
              start_date, expiry_date, is_renewal, term_type,
              premium, latest_premium, is_active, commission_rate, billing_type,
              policy_status, insurance_company_id, branch_id,
              writing_user_id, servicing_user_id, commission_agreement_id,
              created_at, updated_at, _version)
             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,
                     CURRENT_DATE, CURRENT_DATE, 1)
             RETURNING id",
        )
        .bind(&body.client_customer_code)
        .bind(&body.policy_number)
        .bind(body.line_of_business_id)
        .bind(body.start_date)
        .bind(body.expiry_date)
        .bind(body.is_renewal.unwrap_or(false))
        .bind(body.term_type)
        .bind(body.premium)
        .bind(body.latest_premium.or(body.premium))
        .bind(body.is_active.unwrap_or(true))
        .bind(body.commission_rate)
        .bind(body.billing_type.as_deref().unwrap_or("company_bill"))
        .bind(body.policy_status.as_deref().unwrap_or("active"))
        .bind(body.insurance_company_id)
        .bind(branch_id)
        .bind(writing_user_id)
        .bind(body.servicing_user_id)
        .bind(body.commission_agreement_id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?,
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((StatusCode::CREATED, Json(row)))
}

// ─── PUT /api/policies/:id ───────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdatePolicyBody {
    #[serde(rename = "version")]
    pub version: Option<i32>,
    pub line_of_business_id: Option<i32>,
    pub start_date: Option<NaiveDate>,
    pub expiry_date: Option<NaiveDate>,
    pub is_renewal: Option<bool>,
    pub term_type: Option<String>,
    pub premium: Option<Decimal>,
    pub latest_premium: Option<Decimal>,
    pub is_active: Option<bool>,
    pub commission_rate: Option<Decimal>,
    pub billing_type: Option<String>,
    pub policy_status: Option<String>,
    pub cancellation_date: Option<NaiveDate>,
    pub insurance_company_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
    pub servicing_user_id: Option<i32>,
    pub commission_agreement_id: Option<i32>,
    pub actual_commission: Option<Decimal>,
    pub policy_number: Option<String>,
}

pub async fn update_policy(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdatePolicyBody>,
) -> ApiResult<impl IntoResponse> {
    // Load current record to check issued_at and version
    let current = sqlx::query!(
        "SELECT _version, issued_at,
                commission_agreement_id, insurance_company_id, line_of_business_id
         FROM policy WHERE id = $1",
        id
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    // Optimistic locking (only when version is provided)
    if let Some(v) = body.version {
        if current._version != v {
            return Err(AppError::VersionConflict {
                current_version: current._version,
                provided_version: v,
            });
        }
    }

    // Once issued, lock commission_agreement_id / insurance_company_id / line_of_business_id
    if current.issued_at.is_some() {
        let mut locked: Vec<&str> = Vec::new();
        if body.commission_agreement_id.is_some() { locked.push("commission_agreement_id"); }
        if body.insurance_company_id.is_some() { locked.push("insurance_company_id"); }
        if body.line_of_business_id.is_some() { locked.push("line_of_business_id"); }
        if !locked.is_empty() {
            return Err(AppError::BadRequest(format!(
                "Fields {:?} cannot be changed after a policy has been issued.",
                locked
            )));
        }
    }

    // Apply partial update fields
    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new("UPDATE policy SET updated_at = CURRENT_DATE, _version = _version + 1");
    if let Some(v) = &body.policy_number {
        qb.push(", policy_number = ").push_bind(v.clone());
    }
    if let Some(v) = body.line_of_business_id {
        qb.push(", line_of_business_id = ").push_bind(v);
    }
    if let Some(v) = body.start_date {
        qb.push(", start_date = ").push_bind(v);
    }
    if let Some(v) = body.expiry_date {
        qb.push(", expiry_date = ").push_bind(v);
    }
    if let Some(v) = body.is_renewal {
        qb.push(", is_renewal = ").push_bind(v);
    }
    if let Some(ref v) = body.term_type {
        qb.push(", term_type = ").push_bind(v.clone());
    }
    if let Some(v) = body.premium {
        qb.push(", premium = ").push_bind(v);
    }
    if let Some(v) = body.latest_premium {
        qb.push(", latest_premium = ").push_bind(v);
    }
    if let Some(v) = body.is_active {
        qb.push(", is_active = ").push_bind(v);
    }
    if let Some(v) = body.commission_rate {
        qb.push(", commission_rate = ").push_bind(v);
    }
    if let Some(ref v) = body.billing_type {
        qb.push(", billing_type = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.policy_status {
        qb.push(", policy_status = ").push_bind(v.clone());
    }
    if let Some(v) = body.cancellation_date {
        qb.push(", cancellation_date = ").push_bind(v);
    }
    if let Some(v) = body.insurance_company_id {
        qb.push(", insurance_company_id = ").push_bind(v);
    }
    if let Some(v) = body.branch_id {
        qb.push(", branch_id = ").push_bind(v);
    }
    if let Some(v) = body.writing_user_id {
        qb.push(", writing_user_id = ").push_bind(v);
    }
    if let Some(v) = body.servicing_user_id {
        qb.push(", servicing_user_id = ").push_bind(v);
    }
    if let Some(v) = body.commission_agreement_id {
        qb.push(", commission_agreement_id = ").push_bind(v);
    }
    if let Some(v) = body.actual_commission {
        qb.push(", actual_commission = ").push_bind(v);
    }
    qb.push(" WHERE id = ").push_bind(id);

    qb.build().execute(&state.db).await.map_err(AppError::Database)?;

    let updated = sqlx::query_as::<_, PolicyRow>(
        &format!("{} WHERE id = $1", POLICY_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(updated))
}

// ─── DELETE /api/policies/:id ────────────────────────────────────────────────

pub async fn delete_policy(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let result = sqlx::query!("DELETE FROM policy WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if result.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(StatusCode::NO_CONTENT)
}

// ─── POST /api/policies/:id/issue ────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct IssueBody {
    pub transaction_date: Option<NaiveDate>,
    pub statement_month: Option<String>,
    pub commission_agreement_id: Option<i32>,
    pub notes: Option<String>,
}

pub async fn issue_policy(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<serde_json::Value>,
) -> ApiResult<impl IntoResponse> {
    let body: IssueBody = serde_json::from_value(body)
        .map_err(|e| AppError::BadRequest(e.to_string()))?;

    // Verify policy exists and isn't already issued
    let policy = sqlx::query!(
        "SELECT id, issued_at, commission_agreement_id, writing_user_id
         FROM policy WHERE id = $1",
        id
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    if policy.issued_at.is_some() {
        return Err(AppError::BadRequest("Policy is already issued".to_string()));
    }

    let mut tx = state.db.begin().await.map_err(AppError::Database)?;

    // Override commission agreement if provided
    if let Some(agreement_id) = body.commission_agreement_id {
        sqlx::query!(
            "UPDATE policy SET commission_agreement_id = $1 WHERE id = $2",
            agreement_id, id
        )
        .execute(&mut *tx)
        .await
        .map_err(AppError::Database)?;
    }

    // Set issued_at
    sqlx::query!(
        "UPDATE policy SET issued_at = NOW() WHERE id = $1",
        id
    )
    .execute(&mut *tx)
    .await
    .map_err(AppError::Database)?;

    // Find and sync NBS event
    let nbs_event = sqlx::query!(
        "SELECT pe.id, pe.premium, pe.commission_agreement_id
         FROM policy_event pe
         WHERE pe.policy_id = $1 AND pe.transaction_type = 'NBS'
         LIMIT 1",
        id
    )
    .fetch_optional(&mut *tx)
    .await
    .map_err(AppError::Database)?;

    if let Some(nbs) = nbs_event {
        // Sync current policy values into NBS event
        sqlx::query!(
            "UPDATE policy_event pe
             SET premium = p.premium,
                 commission_agreement_id = p.commission_agreement_id,
                 insurance_company_id = p.insurance_company_id,
                 line_of_business_id = p.line_of_business_id
             FROM policy p
             WHERE pe.id = $1 AND p.id = $2",
            nbs.id, id
        )
        .execute(&mut *tx)
        .await
        .map_err(AppError::Database)?;

        if let Some(ref sm) = body.statement_month {
            sqlx::query!(
                "UPDATE policy_event SET statement_month = $1 WHERE id = $2",
                sm, nbs.id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }
        if let Some(td) = body.transaction_date {
            sqlx::query!(
                "UPDATE policy_event SET transaction_date = $1 WHERE id = $2",
                td, nbs.id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }
        if let Some(ref notes) = body.notes {
            sqlx::query!(
                "UPDATE policy_event SET notes = $1 WHERE id = $2",
                notes, nbs.id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }

        // Fetch refreshed agreement_id (may have been overridden)
        let refreshed = sqlx::query!(
            "SELECT pe.commission_agreement_id, pe.premium
             FROM policy_event pe WHERE pe.id = $1",
            nbs.id
        )
        .fetch_one(&mut *tx)
        .await
        .map_err(AppError::Database)?;

        // Run commission calculation if agreement exists
        if let Some(agreement_id) = refreshed.commission_agreement_id {
            let uid = user.id;
            crate::services::commission_calculator::run_for_event(
                &mut tx,
                nbs.id,
                id,
                agreement_id,
                uid,
            )
            .await?;
        }
    }

    tx.commit().await.map_err(AppError::Database)?;

    let updated = sqlx::query_as::<_, PolicyRow>(
        &format!("{} WHERE id = $1", POLICY_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "policy": updated })))
}

// ─── POST /api/policies/:id/actions ──────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct PolicyActionBody {
    pub action: String,
    pub start_date: Option<NaiveDate>,
    pub expiry_date: Option<NaiveDate>,
    pub premium: Option<Decimal>,
    pub commission_rate: Option<Decimal>,
    pub commission_agreement_id: Option<i32>,
    pub statement_month: Option<String>,
    pub transaction_date: Option<NaiveDate>,
    pub notes: Option<String>,
}

pub async fn perform_policy_action(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<PolicyActionBody>,
) -> ApiResult<impl IntoResponse> {
    let policy = sqlx::query_as::<_, PolicyRow>(
        &format!("{} WHERE id = $1", POLICY_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    let transaction_type = match body.action.as_str() {
        "renewal"       => "RWL",
        "policy_change" => "PCH",
        "cancel"        => "XLC",
        "reinstate"     => "REI",
        "non_renew"     => "NRW",
        "lapse"         => "LAP",
        other => return Err(AppError::BadRequest(format!("Unknown action: {}", other))),
    };

    // Validate required fields per action
    match body.action.as_str() {
        "renewal" => {
            if body.start_date.is_none() {
                return Err(AppError::BadRequest("start_date is required for renewal".to_string()));
            }
            if body.premium.is_none() {
                return Err(AppError::BadRequest("premium is required for renewal".to_string()));
            }
        }
        "policy_change" => {
            if body.statement_month.is_none() {
                return Err(AppError::BadRequest("statement_month is required for policy change".to_string()));
            }
            if body.premium.is_none() {
                return Err(AppError::BadRequest("premium is required for policy_change".to_string()));
            }
        }
        "cancel" | "reinstate" => {
            if body.start_date.is_none() {
                return Err(AppError::BadRequest(format!("start_date is required for {}", body.action)));
            }
        }
        _ => {}
    }

    let mut tx = state.db.begin().await.map_err(AppError::Database)?;

    if body.action == "renewal" {
        // CREATE a new policy record for the new term
        let start_date = body.start_date.unwrap();
        let expiry_date = body.expiry_date.unwrap_or_else(|| {
            // Default: 1 year from start
            start_date
                .with_year(start_date.year() + 1)
                .unwrap_or(start_date)
        });
        let commission_rate = body.commission_rate.or(policy.commission_rate);
        let agreement_id = body.commission_agreement_id.or(policy.commission_agreement_id);

        let new_policy_id = sqlx::query_scalar::<_, i32>(
            "INSERT INTO policy
             (client_customer_code, policy_number, line_of_business_id,
              insurance_company_id, start_date, expiry_date,
              premium, latest_premium, commission_rate,
              is_renewal, is_active, policy_status, term_type,
              branch_id, writing_user_id, servicing_user_id,
              billing_type, commission_agreement_id,
              issued_at, created_at, updated_at, _version)
             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,
                     true, true, 'active', 'RWL',
                     $10,$11,$12,$13,$14,
                     NOW(), CURRENT_DATE, CURRENT_DATE, 1)
             RETURNING id",
        )
        .bind(&policy.client_customer_code)
        .bind(&policy.policy_number)
        .bind(policy.line_of_business_id)
        .bind(policy.insurance_company_id)
        .bind(start_date)
        .bind(expiry_date)
        .bind(body.premium)
        .bind(body.premium)
        .bind(commission_rate)
        .bind(policy.branch_id.or(user.branch_id))
        .bind(Some(user.id))
        .bind(policy.servicing_user_id)
        .bind(policy.billing_type.as_deref().unwrap_or("company_bill"))
        .bind(agreement_id)
        .fetch_one(&mut *tx)
        .await
        .map_err(AppError::Database)?;

        // Mark old policy as renewed/inactive
        sqlx::query!(
            "UPDATE policy SET is_active = false, policy_status = 'renewed' WHERE id = $1",
            id
        )
        .execute(&mut *tx)
        .await
        .map_err(AppError::Database)?;

        // Create RWL event on new policy
        let event_id = create_policy_event_tx(
            &mut tx,
            new_policy_id,
            &policy.client_customer_code,
            &policy.policy_number,
            transaction_type,
            body.start_date,
            body.expiry_date.or(Some(expiry_date)),
            body.transaction_date,
            body.premium,
            commission_rate,
            agreement_id,
            body.statement_month.as_deref(),
            body.notes.as_deref(),
            policy.branch_id.or(user.branch_id),
            Some(user.id),
            policy.line_of_business_id,
            policy.insurance_company_id,
        )
        .await?;

        // Run commission calc if agreement set
        if let Some(agr_id) = agreement_id {
            crate::services::commission_calculator::run_for_event(
                &mut tx, event_id, new_policy_id, agr_id, user.id,
            )
            .await?;
        }

        tx.commit().await.map_err(AppError::Database)?;

        let new_policy = sqlx::query_as::<_, PolicyRow>(
            &format!("{} WHERE id = $1", POLICY_SELECT),
        )
        .bind(new_policy_id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

        return Ok((
            StatusCode::OK,
            Json(json!({
                "policy": new_policy,
                "created_event": { "id": event_id, "transaction_type": "RWL" },
            })),
        ));
    }

    // ── Non-renewal actions (PCH, XLC, REI, NRW, LAP) ───────────────────────
    let effective_start = match body.action.as_str() {
        "non_renew" | "lapse" => body.start_date.or(policy.expiry_date),
        "policy_change"       => body.start_date.or(Some(policy.start_date)),
        _                     => body.start_date,
    };

    let agreement_id = body.commission_agreement_id.or(policy.commission_agreement_id);

    let event_id = create_policy_event_tx(
        &mut tx,
        id,
        &policy.client_customer_code,
        &policy.policy_number,
        transaction_type,
        effective_start,
        body.expiry_date.or(policy.expiry_date),
        body.transaction_date,
        body.premium.or(policy.latest_premium),
        body.commission_rate.or(policy.commission_rate),
        agreement_id,
        body.statement_month.as_deref(),
        body.notes.as_deref(),
        policy.branch_id.or(user.branch_id),
        Some(user.id),
        policy.line_of_business_id,
        policy.insurance_company_id,
    )
    .await?;

    // Update policy state based on action
    match body.action.as_str() {
        "cancel" => {
            sqlx::query!(
                "UPDATE policy SET is_active = false, policy_status = 'cancelled',
                 cancellation_date = $1, updated_at = CURRENT_DATE
                 WHERE id = $2",
                effective_start, id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }
        "non_renew" => {
            sqlx::query!(
                "UPDATE policy SET is_active = false, policy_status = 'non_renewed',
                 updated_at = CURRENT_DATE WHERE id = $1",
                id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }
        "lapse" => {
            sqlx::query!(
                "UPDATE policy SET is_active = false, policy_status = 'lapsed',
                 updated_at = CURRENT_DATE WHERE id = $1",
                id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }
        "reinstate" => {
            sqlx::query!(
                "UPDATE policy SET is_active = true, policy_status = 'active',
                 cancellation_date = NULL, updated_at = CURRENT_DATE WHERE id = $1",
                id
            )
            .execute(&mut *tx)
            .await
            .map_err(AppError::Database)?;
        }
        "policy_change" => {
            if let Some(p) = body.premium {
                sqlx::query!(
                    "UPDATE policy SET latest_premium = $1, updated_at = CURRENT_DATE WHERE id = $2",
                    p, id
                )
                .execute(&mut *tx)
                .await
                .map_err(AppError::Database)?;
            }
        }
        _ => {}
    }

    // Run commission calc if agreement and policy is issued
    if let Some(agr_id) = agreement_id {
        if policy.issued_at.is_some() {
            crate::services::commission_calculator::run_for_event(
                &mut tx, event_id, id, agr_id, user.id,
            )
            .await?;
        }
    }

    tx.commit().await.map_err(AppError::Database)?;

    let updated = sqlx::query_as::<_, PolicyRow>(
        &format!("{} WHERE id = $1", POLICY_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((
        StatusCode::OK,
        Json(json!({
            "policy": updated,
            "created_event": { "id": event_id, "transaction_type": transaction_type },
        })),
    ))
}

// ─── Internal helper: create a policy_event inside a transaction ──────────────

#[allow(clippy::too_many_arguments)]
async fn create_policy_event_tx(
    tx: &mut sqlx::Transaction<'_, sqlx::Postgres>,
    policy_id: i32,
    client_customer_code: &str,
    policy_number: &str,
    transaction_type: &str,
    start_date: Option<NaiveDate>,
    expiry_date: Option<NaiveDate>,
    transaction_date: Option<NaiveDate>,
    premium: Option<Decimal>,
    commission_rate: Option<Decimal>,
    commission_agreement_id: Option<i32>,
    statement_month: Option<&str>,
    notes: Option<&str>,
    branch_id: Option<i32>,
    writing_user_id: Option<i32>,
    line_of_business_id: Option<i32>,
    insurance_company_id: Option<i32>,
) -> Result<i32, AppError> {
    let effective_tx_date = transaction_date.or(start_date);
    let tx_category = event_category(transaction_type);

    let event_id = sqlx::query_scalar::<_, i32>(
        "INSERT INTO policy_event
         (policy_id, client_customer_code, policy_number, transaction_type,
          start_date, expiry_date, transaction_date,
          premium, commission_rate, commission_agreement_id,
          statement_month, notes, branch_id, writing_user_id,
          line_of_business_id, insurance_company_id,
          transaction_category, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,
                 CURRENT_DATE, CURRENT_DATE)
         RETURNING id",
    )
    .bind(policy_id)
    .bind(client_customer_code)
    .bind(policy_number)
    .bind(transaction_type)
    .bind(start_date)
    .bind(expiry_date)
    .bind(effective_tx_date)
    .bind(premium)
    .bind(commission_rate)
    .bind(commission_agreement_id)
    .bind(statement_month)
    .bind(notes)
    .bind(branch_id)
    .bind(writing_user_id)
    .bind(line_of_business_id)
    .bind(insurance_company_id)
    .bind(tx_category)
    .fetch_one(&mut **tx)
    .await
    .map_err(AppError::Database)?;

    Ok(event_id)
}

pub fn event_category(tx_type: &str) -> &'static str {
    match tx_type {
        "NBS" | "RWL" => "inception",
        "PCH" | "RII" => "endorsement",
        "REI"         => "reinstatement",
        "XLC"         => "cancellation",
        "NRW"         => "non_renewal",
        "LAP"         => "cancellation",
        _             => "endorsement",
    }
}

// ─── NaiveDate year helper ────────────────────────────────────────────────────

trait WithYear {
    fn with_year(self, year: i32) -> Option<Self> where Self: Sized;
}

impl WithYear for NaiveDate {
    fn with_year(self, year: i32) -> Option<Self> {
        NaiveDate::from_ymd_opt(year, self.month(), self.day())
    }
}

use chrono::Datelike;
