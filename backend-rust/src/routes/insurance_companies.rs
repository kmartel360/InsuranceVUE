use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    routing::get,
};
use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route(
            "/api/insurance-companies",
            get(list_insurance_companies).post(create_insurance_company),
        )
        .route(
            "/api/insurance-companies/{id}",
            get(get_insurance_company)
                .put(update_insurance_company)
                .delete(delete_insurance_company),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct InsuranceCompanyRow {
    pub id: i32,
    pub name: String,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub phone: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
    pub created_at: Option<NaiveDate>,
}

const IC_SELECT: &str = "SELECT id, name, address1, address2, city, province, postal_code,
    phone, phones, emails, created_at FROM insurance_company";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
    pub search: Option<String>,
}

// ─── GET /api/insurance-companies ────────────────────────────────────────────

pub async fn list_insurance_companies(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(500).clamp(1, 1000);
    let offset = (page - 1) * per_page;

    let (where_clause, search_bind): (String, Option<String>) = if let Some(ref s) = params.search {
        (
            " WHERE name ILIKE $1".to_string(),
            Some(format!("%{}%", s)),
        )
    } else {
        (String::new(), None)
    };

    let count_sql = format!(
        "SELECT COUNT(*) FROM insurance_company{}",
        where_clause
    );
    let select_sql = format!(
        "{}{} ORDER BY name LIMIT {} OFFSET {}",
        IC_SELECT, where_clause, per_page, offset
    );

    let total: i64 = if let Some(ref val) = search_bind {
        sqlx::query_scalar(&count_sql)
            .bind(val)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
    } else {
        sqlx::query_scalar(&count_sql)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
    };

    let companies: Vec<InsuranceCompanyRow> = if let Some(ref val) = search_bind {
        sqlx::query_as(&select_sql)
            .bind(val)
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?
    } else {
        sqlx::query_as(&select_sql)
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?
    };

    Ok(Json(json!({
        "data": companies,
        "total": total,
        "page": page,
        "per_page": per_page,
    })))
}

// ─── GET /api/insurance-companies/:id ────────────────────────────────────────

pub async fn get_insurance_company(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<InsuranceCompanyRow>> {
    let company = sqlx::query_as::<_, InsuranceCompanyRow>(
        &format!("{} WHERE id = $1", IC_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(company))
}

// ─── POST /api/insurance-companies ───────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateInsuranceCompanyBody {
    pub name: String,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub phone: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
}

pub async fn create_insurance_company(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateInsuranceCompanyBody>,
) -> ApiResult<(StatusCode, Json<InsuranceCompanyRow>)> {
    let row = sqlx::query_as::<_, InsuranceCompanyRow>(
        "INSERT INTO insurance_company
         (name, address1, address2, city, province, postal_code, phone, phones, emails, created_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9, CURRENT_DATE)
         RETURNING id, name, address1, address2, city, province, postal_code,
                   phone, phones, emails, created_at",
    )
    .bind(&body.name)
    .bind(&body.address1)
    .bind(&body.address2)
    .bind(&body.city)
    .bind(&body.province)
    .bind(&body.postal_code)
    .bind(&body.phone)
    .bind(&body.phones)
    .bind(&body.emails)
    .fetch_one(&state.db)
    .await
    .map_err(|e| {
        let msg = e.to_string();
        if msg.contains("unique") || msg.contains("duplicate") {
            AppError::Conflict("A company with this name already exists".to_string())
        } else {
            AppError::Database(e)
        }
    })?;

    Ok((StatusCode::CREATED, Json(row)))
}

// ─── PUT /api/insurance-companies/:id ────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateInsuranceCompanyBody {
    pub name: Option<String>,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub phone: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
}

pub async fn update_insurance_company(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateInsuranceCompanyBody>,
) -> ApiResult<Json<InsuranceCompanyRow>> {
    // Check exists
    let exists: bool = sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM insurance_company WHERE id = $1)")
        .bind(id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let mut builder = sqlx::QueryBuilder::<sqlx::Postgres>::new("UPDATE insurance_company SET ");
    let mut sep = builder.separated(", ");

    if let Some(ref v) = body.name       { sep.push("name = ");         sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.address1   { sep.push("address1 = ");     sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.address2   { sep.push("address2 = ");     sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.city       { sep.push("city = ");         sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.province   { sep.push("province = ");     sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.postal_code{ sep.push("postal_code = ");  sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.phone      { sep.push("phone = ");        sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.phones     { sep.push("phones = ");       sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.emails     { sep.push("emails = ");       sep.push_bind_unseparated(v); }

    builder.push(" WHERE id = ");
    builder.push_bind(id);
    builder.push(
        " RETURNING id, name, address1, address2, city, province, postal_code,
          phone, phones, emails, created_at",
    );

    let row = builder
        .build_query_as::<InsuranceCompanyRow>()
        .fetch_one(&state.db)
        .await
        .map_err(|e| {
            let msg = e.to_string();
            if msg.contains("unique") || msg.contains("duplicate") {
                AppError::Conflict("A company with this name already exists".to_string())
            } else {
                AppError::Database(e)
            }
        })?;

    Ok(Json(row))
}

// ─── DELETE /api/insurance-companies/:id ─────────────────────────────────────

pub async fn delete_insurance_company(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<StatusCode> {
    let company = sqlx::query_as::<_, InsuranceCompanyRow>(
        &format!("{} WHERE id = $1", IC_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    // Guard: cannot delete if policies reference this company
    let policy_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM policy WHERE insurance_company_id = $1")
            .bind(company.id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    if policy_count > 0 {
        return Err(AppError::Conflict(format!(
            "Cannot delete company with {} related policies",
            policy_count
        )));
    }

    sqlx::query!("DELETE FROM insurance_company WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(StatusCode::NO_CONTENT)
}
