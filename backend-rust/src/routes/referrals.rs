use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    routing::get,
};
use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use serde_json::json;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/referrals", get(list_referrals).post(create_referral))
        .route(
            "/api/referrals/{id}",
            get(get_referral).put(update_referral).delete(delete_referral),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct ReferralRow {
    pub id: i32,
    pub referrer_customer_code: Option<String>,
    pub referrer_name: Option<String>,
    pub prospect_name: String,
    pub prospect_phone: Option<String>,
    pub prospect_email: Option<String>,
    pub status: String,
    pub notes: Option<String>,
    pub created_at: NaiveDate,
    pub updated_at: NaiveDate,
    pub converted_customer_code: Option<String>,
}

const REFERRAL_SELECT: &str =
    "SELECT r.id, r.referrer_customer_code,
            (c.first_name || ' ' || c.last_name) AS referrer_name,
            r.prospect_name, r.prospect_phone, r.prospect_email,
            r.status, r.notes, r.created_at, r.updated_at,
            r.converted_customer_code
     FROM referral r
     LEFT JOIN client c ON c.customer_code = r.referrer_customer_code";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
    #[serde(rename = "filter[status_eq]")]
    pub status_eq: Option<String>,
    #[serde(rename = "filter[referrer_customer_code_eq]")]
    pub referrer_customer_code_eq: Option<String>,
}

// ─── GET /api/referrals ───────────────────────────────────────────────────────

pub async fn list_referrals(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<serde_json::Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(25).clamp(1, 500);
    let offset = (page - 1) * per_page;

    // Build WHERE conditions
    let mut conditions: Vec<String> = Vec::new();
    let mut binds: Vec<String> = Vec::new();

    if let Some(ref s) = params.status_eq {
        binds.push(s.clone());
        conditions.push(format!("r.status = ${}", binds.len()));
    }
    if let Some(ref c) = params.referrer_customer_code_eq {
        binds.push(c.clone());
        conditions.push(format!("r.referrer_customer_code = ${}", binds.len()));
    }

    let where_clause = if conditions.is_empty() {
        String::new()
    } else {
        format!(" WHERE {}", conditions.join(" AND "))
    };

    let count_sql = format!("SELECT COUNT(*) FROM referral r{}", where_clause);
    let select_sql = format!(
        "{}{} ORDER BY r.created_at DESC LIMIT {} OFFSET {}",
        REFERRAL_SELECT, where_clause, per_page, offset
    );

    let total: i64 = {
        let mut q = sqlx::query_scalar(&count_sql);
        for b in &binds {
            q = q.bind(b);
        }
        q.fetch_one(&state.db).await.map_err(AppError::Database)?
    };

    let rows: Vec<ReferralRow> = {
        let mut q = sqlx::query_as(&select_sql);
        for b in &binds {
            q = q.bind(b);
        }
        q.fetch_all(&state.db).await.map_err(AppError::Database)?
    };

    Ok(Json(json!({
        "data": rows,
        "total": total,
        "page": page,
        "per_page": per_page,
    })))
}

// ─── GET /api/referrals/:id ───────────────────────────────────────────────────

pub async fn get_referral(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<ReferralRow>> {
    let row = sqlx::query_as::<_, ReferralRow>(
        &format!("{} WHERE r.id = $1", REFERRAL_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/referrals ──────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateReferralBody {
    pub prospect_name: String,
    pub referrer_customer_code: Option<String>,
    pub prospect_phone: Option<String>,
    pub prospect_email: Option<String>,
    pub status: Option<String>,
    pub notes: Option<String>,
}

pub async fn create_referral(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateReferralBody>,
) -> ApiResult<(StatusCode, Json<ReferralRow>)> {
    // Validate referrer exists if provided
    if let Some(ref code) = body.referrer_customer_code {
        let exists: bool =
            sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)")
                .bind(code)
                .fetch_one(&state.db)
                .await
                .map_err(AppError::Database)?;
        if !exists {
            return Err(AppError::BadRequest("Referrer client not found".to_string()));
        }
    }

    let status = body.status.as_deref().unwrap_or("new");

    let id: i32 = sqlx::query_scalar(
        "INSERT INTO referral
         (referrer_customer_code, prospect_name, prospect_phone, prospect_email,
          status, notes, created_at, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, CURRENT_DATE, CURRENT_DATE)
         RETURNING id",
    )
    .bind(&body.referrer_customer_code)
    .bind(&body.prospect_name)
    .bind(&body.prospect_phone)
    .bind(&body.prospect_email)
    .bind(status)
    .bind(&body.notes)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ReferralRow>(
        &format!("{} WHERE r.id = $1", REFERRAL_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((StatusCode::CREATED, Json(row)))
}

// ─── PUT /api/referrals/:id ───────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateReferralBody {
    pub referrer_customer_code: Option<String>,
    pub prospect_name: Option<String>,
    pub prospect_phone: Option<String>,
    pub prospect_email: Option<String>,
    pub status: Option<String>,
    pub notes: Option<String>,
    pub converted_customer_code: Option<String>,
}

pub async fn update_referral(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateReferralBody>,
) -> ApiResult<Json<ReferralRow>> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM referral WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    // Validate referrer if being updated
    if let Some(ref code) = body.referrer_customer_code {
        let exists: bool =
            sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)")
                .bind(code)
                .fetch_one(&state.db)
                .await
                .map_err(AppError::Database)?;
        if !exists {
            return Err(AppError::BadRequest("Referrer client not found".to_string()));
        }
    }

    let mut builder =
        sqlx::QueryBuilder::<sqlx::Postgres>::new("UPDATE referral SET updated_at = CURRENT_DATE");

    if let Some(ref v) = body.referrer_customer_code  { builder.push(", referrer_customer_code = ");  builder.push_bind(v); }
    if let Some(ref v) = body.prospect_name           { builder.push(", prospect_name = ");           builder.push_bind(v); }
    if let Some(ref v) = body.prospect_phone          { builder.push(", prospect_phone = ");          builder.push_bind(v); }
    if let Some(ref v) = body.prospect_email          { builder.push(", prospect_email = ");          builder.push_bind(v); }
    if let Some(ref v) = body.status                  { builder.push(", status = ");                  builder.push_bind(v); }
    if let Some(ref v) = body.notes                   { builder.push(", notes = ");                   builder.push_bind(v); }
    if let Some(ref v) = body.converted_customer_code { builder.push(", converted_customer_code = "); builder.push_bind(v); }

    builder.push(" WHERE id = ");
    builder.push_bind(id);

    builder
        .build()
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ReferralRow>(
        &format!("{} WHERE r.id = $1", REFERRAL_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(row))
}

// ─── DELETE /api/referrals/:id ────────────────────────────────────────────────

pub async fn delete_referral(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<serde_json::Value>> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM referral WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query!("DELETE FROM referral WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({ "message": "Referral deleted successfully" })))
}
