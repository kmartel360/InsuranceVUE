use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    routing::{get, post},
};
use chrono::{NaiveDate, NaiveDateTime};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/prospects", get(list_prospects).post(create_prospect))
        .route(
            "/api/prospects/{id}",
            get(get_prospect).put(update_prospect).delete(delete_prospect),
        )
        .route("/api/prospects/{id}/convert", post(convert_prospect))
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct ProspectRow {
    pub id: i32,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub assigned_user_id: Option<i32>,
    pub customer_type: String,
    pub first_name: Option<String>,
    pub last_name: Option<String>,
    pub company_name: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
    pub address: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub source: Option<String>,
    pub status: String,
    pub lines_of_business_interest: Option<Value>,
    pub estimated_annual_premium: Option<Decimal>,
    pub notes: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
    pub converted_at: Option<NaiveDateTime>,
    pub converted_client_code: Option<String>,
    pub created_at: NaiveDateTime,
    pub updated_at: NaiveDateTime,
}

const PROSPECT_SELECT: &str =
    "SELECT id, brokerage_id, branch_id, assigned_user_id, customer_type,
            first_name, last_name, company_name, phones, emails,
            address, city, province, postal_code,
            source, status, lines_of_business_interest, estimated_annual_premium,
            notes, follow_up_date, converted_at, converted_client_code,
            created_at, updated_at
     FROM prospects";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
    pub status: Option<String>,
    pub assigned_user_id: Option<i32>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub search: Option<String>,
}

// ─── GET /api/prospects ───────────────────────────────────────────────────────

pub async fn list_prospects(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(50).clamp(1, 500);
    let offset = (page - 1) * per_page;

    let mut conditions: Vec<String> = Vec::new();
    let mut str_binds: Vec<String> = Vec::new();
    let mut int_binds: Vec<i32> = Vec::new();

    // We'll build a combined bind index approach using a consistent ordering:
    // str params first, then int params. Track param index manually.
    let mut param_idx: usize = 0;

    if let Some(ref v) = params.status {
        param_idx += 1;
        str_binds.push(v.clone());
        conditions.push(format!("status = ${}", param_idx));
    }
    if let Some(v) = params.assigned_user_id {
        param_idx += 1;
        int_binds.push(v);
        conditions.push(format!("assigned_user_id = ${}", param_idx));
    }
    if let Some(v) = params.brokerage_id {
        param_idx += 1;
        int_binds.push(v);
        conditions.push(format!("brokerage_id = ${}", param_idx));
    }
    if let Some(v) = params.branch_id {
        param_idx += 1;
        int_binds.push(v);
        conditions.push(format!("branch_id = ${}", param_idx));
    }
    if let Some(ref s) = params.search {
        let like = format!("%{}%", s);
        param_idx += 1;
        let p = param_idx;
        str_binds.push(like.clone());
        str_binds.push(like.clone());
        str_binds.push(like.clone());
        conditions.push(format!(
            "(first_name ILIKE ${0} OR last_name ILIKE ${0} OR company_name ILIKE ${0})",
            p
        ));
        // The three ILIKE binds share the same placeholder via QueryBuilder workaround —
        // since raw SQL can't reuse `$N` with different values, we use the same bind once
        // and reference it three times. Pop the extra two we pushed.
        str_binds.pop();
        str_binds.pop();
    }

    let where_clause = if conditions.is_empty() {
        String::new()
    } else {
        format!(" WHERE {}", conditions.join(" AND "))
    };

    let count_sql = format!("SELECT COUNT(*) FROM prospects{}", where_clause);
    let select_sql = format!(
        "{}{} ORDER BY created_at DESC LIMIT {} OFFSET {}",
        PROSPECT_SELECT, where_clause, per_page, offset
    );

    // Bind str_binds first, then int_binds (matches param_idx ordering above)
    let total: i64 = {
        let mut q = sqlx::query_scalar(&count_sql);
        for b in &str_binds { q = q.bind(b); }
        for b in &int_binds { q = q.bind(b); }
        q.fetch_one(&state.db).await.map_err(AppError::Database)?
    };

    let rows: Vec<ProspectRow> = {
        let mut q = sqlx::query_as(&select_sql);
        for b in &str_binds { q = q.bind(b); }
        for b in &int_binds { q = q.bind(b); }
        q.fetch_all(&state.db).await.map_err(AppError::Database)?
    };

    if params.page.is_some() {
        Ok(Json(json!({
            "success": true,
            "data": rows,
            "meta": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) / per_page,
            },
        })))
    } else {
        Ok(Json(json!({ "success": true, "data": rows })))
    }
}

// ─── GET /api/prospects/:id ───────────────────────────────────────────────────

pub async fn get_prospect(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = sqlx::query_as::<_, ProspectRow>(
        &format!("{} WHERE id = $1", PROSPECT_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(json!({ "success": true, "data": row })))
}

// ─── POST /api/prospects ──────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateProspectBody {
    pub customer_type: Option<String>,
    pub first_name: Option<String>,
    pub last_name: Option<String>,
    pub company_name: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
    pub address: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub source: Option<String>,
    pub status: Option<String>,
    pub assigned_user_id: Option<i32>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub lines_of_business_interest: Option<Value>,
    pub estimated_annual_premium: Option<Decimal>,
    pub notes: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
}

pub async fn create_prospect(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateProspectBody>,
) -> ApiResult<(StatusCode, Json<Value>)> {
    let customer_type = body.customer_type.as_deref().unwrap_or("personal");
    let status = body.status.as_deref().unwrap_or("new");

    // Require at least one name field
    let has_name = body.company_name.as_ref().map(|s| !s.trim().is_empty()).unwrap_or(false)
        || body.first_name.as_ref().map(|s| !s.trim().is_empty()).unwrap_or(false)
        || body.last_name.as_ref().map(|s| !s.trim().is_empty()).unwrap_or(false);
    if !has_name {
        return Err(AppError::BadRequest(
            "At least one of company_name or first_name/last_name is required.".to_string(),
        ));
    }

    let id: i32 = sqlx::query_scalar(
        "INSERT INTO prospects
         (customer_type, first_name, last_name, company_name,
          phones, emails, address, city, province, postal_code,
          source, status, assigned_user_id, brokerage_id, branch_id,
          lines_of_business_interest, estimated_annual_premium, notes, follow_up_date,
          created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,NOW(),NOW())
         RETURNING id",
    )
    .bind(customer_type)
    .bind(&body.first_name)
    .bind(&body.last_name)
    .bind(&body.company_name)
    .bind(&body.phones)
    .bind(&body.emails)
    .bind(&body.address)
    .bind(&body.city)
    .bind(&body.province)
    .bind(&body.postal_code)
    .bind(&body.source)
    .bind(status)
    .bind(body.assigned_user_id)
    .bind(body.brokerage_id)
    .bind(body.branch_id)
    .bind(&body.lines_of_business_interest)
    .bind(body.estimated_annual_premium)
    .bind(&body.notes)
    .bind(body.follow_up_date)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ProspectRow>(
        &format!("{} WHERE id = $1", PROSPECT_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((StatusCode::CREATED, Json(json!({ "success": true, "data": row }))))
}

// ─── PUT /api/prospects/:id ───────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateProspectBody {
    pub customer_type: Option<String>,
    pub first_name: Option<String>,
    pub last_name: Option<String>,
    pub company_name: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
    pub address: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub source: Option<String>,
    pub status: Option<String>,
    pub assigned_user_id: Option<i32>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub lines_of_business_interest: Option<Value>,
    pub estimated_annual_premium: Option<Decimal>,
    pub notes: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
}

pub async fn update_prospect(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateProspectBody>,
) -> ApiResult<Json<Value>> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM prospects WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let mut builder =
        sqlx::QueryBuilder::<sqlx::Postgres>::new("UPDATE prospects SET updated_at = NOW()");

    if let Some(ref v) = body.customer_type              { builder.push(", customer_type = ");              builder.push_bind(v); }
    if let Some(ref v) = body.first_name                 { builder.push(", first_name = ");                 builder.push_bind(v); }
    if let Some(ref v) = body.last_name                  { builder.push(", last_name = ");                  builder.push_bind(v); }
    if let Some(ref v) = body.company_name               { builder.push(", company_name = ");               builder.push_bind(v); }
    if let Some(ref v) = body.phones                     { builder.push(", phones = ");                     builder.push_bind(v); }
    if let Some(ref v) = body.emails                     { builder.push(", emails = ");                     builder.push_bind(v); }
    if let Some(ref v) = body.address                    { builder.push(", address = ");                    builder.push_bind(v); }
    if let Some(ref v) = body.city                       { builder.push(", city = ");                       builder.push_bind(v); }
    if let Some(ref v) = body.province                   { builder.push(", province = ");                   builder.push_bind(v); }
    if let Some(ref v) = body.postal_code                { builder.push(", postal_code = ");                builder.push_bind(v); }
    if let Some(ref v) = body.source                     { builder.push(", source = ");                     builder.push_bind(v); }
    if let Some(ref v) = body.status                     { builder.push(", status = ");                     builder.push_bind(v); }
    if let Some(v)     = body.assigned_user_id           { builder.push(", assigned_user_id = ");           builder.push_bind(v); }
    if let Some(v)     = body.brokerage_id               { builder.push(", brokerage_id = ");               builder.push_bind(v); }
    if let Some(v)     = body.branch_id                  { builder.push(", branch_id = ");                  builder.push_bind(v); }
    if let Some(ref v) = body.lines_of_business_interest { builder.push(", lines_of_business_interest = "); builder.push_bind(v); }
    if let Some(v)     = body.estimated_annual_premium   { builder.push(", estimated_annual_premium = ");   builder.push_bind(v); }
    if let Some(ref v) = body.notes                      { builder.push(", notes = ");                      builder.push_bind(v); }
    if let Some(v)     = body.follow_up_date             { builder.push(", follow_up_date = ");             builder.push_bind(v); }

    builder.push(" WHERE id = ");
    builder.push_bind(id);

    builder.build().execute(&state.db).await.map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ProspectRow>(
        &format!("{} WHERE id = $1", PROSPECT_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "data": row })))
}

// ─── DELETE /api/prospects/:id ────────────────────────────────────────────────

pub async fn delete_prospect(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM prospects WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query!("DELETE FROM prospects WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "message": "Prospect deleted." })))
}

// ─── POST /api/prospects/:id/convert ─────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ConvertBody {
    pub writing_user_id: Option<i32>,
}

pub async fn convert_prospect(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    body: Option<Json<ConvertBody>>,
) -> ApiResult<(StatusCode, Json<Value>)> {
    let prospect = sqlx::query_as::<_, ProspectRow>(
        &format!("{} WHERE id = $1", PROSPECT_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    // Guard: already converted
    if prospect.converted_client_code.is_some() {
        return Err(AppError::Conflict(format!(
            "Prospect already converted to client {}.",
            prospect.converted_client_code.as_deref().unwrap_or("")
        )));
    }

    let writing_user_id = body
        .as_ref()
        .and_then(|b| b.writing_user_id)
        .or(prospect.assigned_user_id);

    // Build display name
    let display_name = if prospect.customer_type == "commercial" {
        prospect
            .company_name
            .as_deref()
            .unwrap_or("(Converted Prospect)")
            .to_string()
    } else {
        let parts: Vec<&str> = [prospect.first_name.as_deref(), prospect.last_name.as_deref()]
            .iter()
            .filter_map(|p| *p)
            .collect();
        if parts.is_empty() {
            "(Converted Prospect)".to_string()
        } else {
            parts.join(" ")
        }
    };

    // Generate unique 6-digit customer code
    let customer_code = loop {
        let candidate = format!(
            "{:06}",
            rand::random::<u32>() % 900_000 + 100_000
        );
        let taken: bool =
            sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)")
                .bind(&candidate)
                .fetch_one(&state.db)
                .await
                .map_err(AppError::Database)?;
        if !taken {
            break candidate;
        }
    };

    let mut tx = state.db.begin().await.map_err(AppError::Database)?;

    // Insert the new client
    sqlx::query!(
        "INSERT INTO client
         (customer_code, customer_type, name, first_name, last_name, company_name,
          phones, emails, address, city, province, postal_code,
          brokerage_id, branch_id, writing_user_id, active, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,true,CURRENT_DATE,CURRENT_DATE)",
        customer_code,
        prospect.customer_type,
        display_name,
        prospect.first_name,
        prospect.last_name,
        prospect.company_name,
        prospect.phones,
        prospect.emails,
        prospect.address,
        prospect.city,
        prospect.province,
        prospect.postal_code,
        prospect.brokerage_id,
        prospect.branch_id,
        writing_user_id,
    )
    .execute(&mut *tx)
    .await
    .map_err(AppError::Database)?;

    // Mark prospect as won / converted
    sqlx::query!(
        "UPDATE prospects SET status = 'won', converted_at = NOW(),
         converted_client_code = $1, updated_at = NOW() WHERE id = $2",
        customer_code,
        id,
    )
    .execute(&mut *tx)
    .await
    .map_err(AppError::Database)?;

    tx.commit().await.map_err(AppError::Database)?;

    let updated = sqlx::query_as::<_, ProspectRow>(
        &format!("{} WHERE id = $1", PROSPECT_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((
        StatusCode::CREATED,
        Json(json!({
            "success": true,
            "message": "Prospect successfully converted to client.",
            "customer_code": customer_code,
            "data": updated,
        })),
    ))
}
