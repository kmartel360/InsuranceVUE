use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{delete, get, post, put},
};
use chrono::{NaiveDate, NaiveDateTime};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::postgres::Postgres;
use sqlx::QueryBuilder;
use std::collections::HashMap;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/clients", get(list_clients).post(create_client))
        .route("/api/clients/search", get(search_clients))
        .route(
            "/api/clients/{customer_code}",
            get(get_client).put(update_client).delete(delete_client),
        )
        .route("/api/clients/{customer_code}/todos", get(get_client_todos))
}

// ─── Shared row type ─────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct ClientRow {
    pub customer_code: String,
    pub customer_type: Option<String>,
    pub name: String,
    pub first_name: Option<String>,
    pub last_name: Option<String>,
    pub first_name_2: Option<String>,
    pub last_name_2: Option<String>,
    pub company_name: Option<String>,
    pub contact: Option<String>,
    pub phone: Option<String>,
    pub email: Option<String>,
    pub phones: Option<sqlx::types::Json<Value>>,
    pub emails: Option<sqlx::types::Json<Value>>,
    pub address: Option<String>,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub active: Option<bool>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
    #[serde(rename = "version")]
    #[sqlx(rename = "_version")]
    pub version: i32,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
}

const CLIENT_SELECT: &str =
    "SELECT customer_code, customer_type, name, first_name, last_name,
            first_name_2, last_name_2, company_name, contact, phone, email,
            phones, emails,
            address, address1, address2, city, province, postal_code,
            active, created_at, updated_at, _version,
            brokerage_id, branch_id, writing_user_id
     FROM client";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize, Default)]
pub struct ListQuery {
    pub page: Option<i64>,
    pub limit: Option<i64>,
    pub sort: Option<String>,
    pub order: Option<String>,
    pub search: Option<String>,
    #[serde(rename = "filter[active_eq]")]
    pub filter_active_eq: Option<String>,
    #[serde(rename = "filter[province_eq]")]
    pub filter_province_eq: Option<String>,
    #[serde(rename = "filter[customer_type_eq]")]
    pub filter_customer_type_eq: Option<String>,
    #[serde(rename = "filter[city_contains]")]
    pub filter_city_contains: Option<String>,
    #[serde(rename = "filter[name_contains]")]
    pub filter_name_contains: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct SearchQuery {
    pub q: Option<String>,
    pub limit: Option<i64>,
}

// ─── GET /api/clients ────────────────────────────────────────────────────────

pub async fn list_clients(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListQuery>,
) -> ApiResult<impl IntoResponse> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.limit.unwrap_or(50).min(500).max(1);
    let offset = (page - 1) * per_page;

    let sort_col = match params.sort.as_deref().unwrap_or("name") {
        "customer_code" => "customer_code",
        "created_at"    => "created_at",
        "updated_at"    => "updated_at",
        "customer_type" => "customer_type",
        "province"      => "province",
        "city"          => "city",
        _               => "name",
    };
    let sort_dir = if params.order.as_deref() == Some("desc") { "DESC" } else { "ASC" };

    // ── Count query (dynamic WHERE) ─────────────────────────────────────────
    let mut cnt: QueryBuilder<Postgres> = QueryBuilder::new("SELECT COUNT(*) FROM client");
    push_where_clauses(&mut cnt, &params);
    let total: i64 = cnt.build_query_scalar()
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    // ── Data query ──────────────────────────────────────────────────────────
    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new(CLIENT_SELECT);
    push_where_clauses(&mut qb, &params);
    qb.push(format!(" ORDER BY {} {} NULLS LAST", sort_col, sort_dir));
    qb.push(" LIMIT ").push_bind(per_page);
    qb.push(" OFFSET ").push_bind(offset);

    let rows = qb
        .build_query_as::<ClientRow>()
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
        Ok(Json(json!({
            "data":  rows,
            "total": total,
        })))
    }
}

/// Push WHERE clauses as parameterized binds onto a QueryBuilder.
fn push_where_clauses(qb: &mut QueryBuilder<Postgres>, params: &ListQuery) {
    let mut has_where = false;

    macro_rules! push_cond {
        ($cond:expr) => {
            if !has_where { qb.push(" WHERE "); has_where = true; } else { qb.push(" AND "); }
            $cond
        };
    }

    if let Some(ref s) = params.search {
        let like = format!("%{}%", s);
        push_cond!({
            qb.push("(name ILIKE ").push_bind(like.clone())
              .push(" OR customer_code ILIKE ").push_bind(like.clone())
              .push(" OR email ILIKE ").push_bind(like.clone())
              .push(" OR phone ILIKE ").push_bind(like.clone())
              .push(")");
        });
    }
    if let Some(ref v) = params.filter_name_contains {
        let like = format!("%{}%", v);
        push_cond!(qb.push("name ILIKE ").push_bind(like));
    }
    if let Some(ref v) = params.filter_active_eq {
        let active = v == "true";
        push_cond!(qb.push("active = ").push_bind(active));
    }
    if let Some(ref v) = params.filter_province_eq {
        push_cond!(qb.push("LOWER(province) = LOWER(").push_bind(v.clone()).push(")"));
    }
    if let Some(ref v) = params.filter_customer_type_eq {
        push_cond!(qb.push("LOWER(customer_type) = LOWER(").push_bind(v.clone()).push(")"));
    }
    if let Some(ref v) = params.filter_city_contains {
        let like = format!("%{}%", v);
        push_cond!(qb.push("city ILIKE ").push_bind(like));
    }
}

// ─── GET /api/clients/search?q=... ──────────────────────────────────────────

pub async fn search_clients(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<SearchQuery>,
) -> ApiResult<impl IntoResponse> {
    let q = params.q.unwrap_or_default();
    let q = q.trim().to_string();
    let limit: i64 = params.limit.unwrap_or(20).min(100);

    if q.is_empty() {
        return Ok(Json(json!([])));
    }

    let search = format!("%{}%", q);

    // Digit-normalised phone search
    let digits_only: String = q.chars().filter(|c| c.is_ascii_digit()).collect();
    let digit_search = format!("%{}%", digits_only);

    let rows = if digits_only.len() >= 4 {
        sqlx::query!(
            r#"SELECT c.customer_code, c.name, c.phone, c.city, c.province,
                      (SELECT p.policy_number FROM policy p
                       WHERE p.client_customer_code = c.customer_code
                         AND LOWER(p.policy_number) LIKE LOWER($1) LIMIT 1) AS matching_policy
               FROM client c
               WHERE c.name ILIKE $1 OR c.customer_code ILIKE $1
                  OR c.phone ILIKE $1 OR c.email ILIKE $1
                  OR REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(c.phone,'-',''),' ',''),'\\(',''),'\\)','') ILIKE $2
                  OR EXISTS (SELECT 1 FROM policy p2
                             WHERE p2.client_customer_code = c.customer_code
                               AND p2.policy_number ILIKE $1)
               LIMIT $3"#,
            search,
            digit_search,
            limit,
        )
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?
        .into_iter()
        .map(|r| json!({
            "customer_code": r.customer_code,
            "name": r.name,
            "phone": r.phone,
            "city": r.city,
            "province": r.province,
            "matching_policy": r.matching_policy,
        }))
        .collect::<Vec<_>>()
    } else {
        sqlx::query!(
            r#"SELECT c.customer_code, c.name, c.phone, c.city, c.province,
                      (SELECT p.policy_number FROM policy p
                       WHERE p.client_customer_code = c.customer_code
                         AND LOWER(p.policy_number) LIKE LOWER($1) LIMIT 1) AS matching_policy
               FROM client c
               WHERE c.name ILIKE $1 OR c.customer_code ILIKE $1
                  OR c.phone ILIKE $1 OR c.email ILIKE $1
                  OR EXISTS (SELECT 1 FROM policy p2
                             WHERE p2.client_customer_code = c.customer_code
                               AND p2.policy_number ILIKE $1)
               LIMIT $2"#,
            search,
            limit,
        )
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?
        .into_iter()
        .map(|r| json!({
            "customer_code": r.customer_code,
            "name": r.name,
            "phone": r.phone,
            "city": r.city,
            "province": r.province,
            "matching_policy": r.matching_policy,
        }))
        .collect::<Vec<_>>()
    };

    Ok(Json(json!(rows)))
}

// ─── GET /api/clients/:customer_code ────────────────────────────────────────

// Structs for include=policies,events
#[derive(Debug, Serialize, sqlx::FromRow)]
struct ClientPolicyRow {
    pub id: i32,
    pub client_customer_code: String,
    pub policy_number: String,
    pub line_of_business_id: Option<i32>,
    pub insurance_company_id: Option<i32>,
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
    pub issued_at: Option<NaiveDateTime>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
    #[serde(rename = "version")]
    #[sqlx(rename = "_version")]
    pub version: i32,
    pub commission_agreement_id: Option<i32>,
    pub actual_commission: Option<Decimal>,
    // joined
    pub insurance_company: Option<String>,
    pub line_of_business: Option<String>,
    pub lob_coverage_type: Option<String>,
}

#[derive(Debug, Serialize, sqlx::FromRow)]
struct ClientEventRow {
    pub id: i32,
    pub policy_id: i32,
    pub policy_number: Option<String>,
    pub transaction_type: Option<String>,
    pub transaction_category: Option<String>,
    pub start_date: Option<NaiveDate>,
    pub expiry_date: Option<NaiveDate>,
    pub transaction_date: Option<NaiveDate>,
    pub premium: Option<Decimal>,
    pub commission_rate: Option<Decimal>,
    pub actual_commission: Option<Decimal>,
    pub statement_month: Option<String>,
    pub notes: Option<String>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
}

#[derive(Debug, Deserialize, Default)]
pub struct GetClientQuery {
    pub include: Option<String>,
}

pub async fn get_client(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(customer_code): Path<String>,
    Query(params): Query<GetClientQuery>,
) -> ApiResult<impl IntoResponse> {
    let row = sqlx::query_as::<_, ClientRow>(
        &format!("{} WHERE customer_code = $1", CLIENT_SELECT)
    )
    .bind(&customer_code)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    let include = params.include.as_deref().unwrap_or("");
    let wants_policies = include.contains("policies");
    let wants_events = include.contains("events");

    if !wants_policies {
        return Ok(Json(serde_json::to_value(&row).unwrap_or(Value::Null)));
    }

    // ── Fetch policies with joined names ─────────────────────────────────────
    let policies_raw: Vec<ClientPolicyRow> = sqlx::query_as(
        "SELECT p.id, p.client_customer_code, p.policy_number,
                p.line_of_business_id, p.insurance_company_id,
                p.start_date, p.expiry_date, p.is_renewal, p.term_type,
                p.premium, p.latest_premium, p.is_active, p.commission_rate,
                p.billing_type, p.policy_status, p.cancellation_date, p.issued_at,
                p.created_at, p.updated_at, p._version,
                p.commission_agreement_id, p.actual_commission,
                ic.name AS insurance_company,
                pt.name AS line_of_business,
                pt.coverage_type AS lob_coverage_type
         FROM policy p
         LEFT JOIN insurance_company ic ON ic.id = p.insurance_company_id
         LEFT JOIN policy_type pt ON pt.id = p.line_of_business_id
         WHERE p.client_customer_code = $1
         ORDER BY p.is_active DESC NULLS LAST, p.start_date DESC NULLS LAST",
    )
    .bind(&customer_code)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    // ── Optionally fetch all events, grouped by policy_id ────────────────────
    let mut events_map: HashMap<i32, Vec<ClientEventRow>> = HashMap::new();
    if wants_events {
        let events: Vec<ClientEventRow> = sqlx::query_as(
            "SELECT id, policy_id, policy_number,
                    transaction_type, transaction_category,
                    start_date, expiry_date, transaction_date,
                    premium, commission_rate, actual_commission,
                    statement_month, notes, created_at, updated_at
             FROM policy_event
             WHERE client_customer_code = $1
               AND deleted_at IS NULL
             ORDER BY transaction_date DESC NULLS LAST",
        )
        .bind(&customer_code)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

        for e in events {
            events_map.entry(e.policy_id).or_default().push(e);
        }
    }

    // ── Build policies array with embedded events ─────────────────────────────
    let policies: Vec<Value> = policies_raw.into_iter().map(|p| {
        let policy_id = p.id;
        let mut val = serde_json::to_value(&p).unwrap_or(Value::Null);
        if wants_events {
            let evs = events_map.remove(&policy_id).unwrap_or_default();
            if let Value::Object(ref mut obj) = val {
                obj.insert("events".into(), serde_json::to_value(evs).unwrap_or(Value::Array(vec![])));
            }
        }
        val
    }).collect();

    // ── Build final client + policies response ────────────────────────────────
    let mut client_val = serde_json::to_value(&row).unwrap_or(Value::Null);
    if let Value::Object(ref mut obj) = client_val {
        obj.insert("policies".into(), Value::Array(policies));
    }

    Ok(Json(client_val))
}

// ─── POST /api/clients ───────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateClientRequest {
    pub customer_code: String,
    pub name: String,
    pub customer_type: Option<String>,
    pub first_name: Option<String>,
    pub last_name: Option<String>,
    pub first_name_2: Option<String>,
    pub last_name_2: Option<String>,
    pub company_name: Option<String>,
    pub contact: Option<String>,
    pub phone: Option<String>,
    pub email: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
    pub address: Option<String>,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub active: Option<bool>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
}

pub async fn create_client(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateClientRequest>,
) -> ApiResult<impl IntoResponse> {
    let today = chrono::Utc::now().date_naive();

    sqlx::query!(
        r#"INSERT INTO client (
               customer_code, name, customer_type, first_name, last_name,
               first_name_2, last_name_2, company_name, contact,
               phone, email, phones, emails,
               address, address1, address2, city, province, postal_code,
               active, created_at, updated_at, _version,
               brokerage_id, branch_id, writing_user_id
           ) VALUES (
               $1, $2, $3, $4, $5, $6, $7, $8, $9,
               $10, $11, $12, $13,
               $14, $15, $16, $17, $18, $19,
               $20, $21, $22, 1,
               $23, $24, $25
           )"#,
        body.customer_code,
        body.name,
        body.customer_type,
        body.first_name,
        body.last_name,
        body.first_name_2,
        body.last_name_2,
        body.company_name,
        body.contact,
        body.phone,
        body.email,
        body.phones as Option<Value>,
        body.emails as Option<Value>,
        body.address,
        body.address1,
        body.address2,
        body.city,
        body.province,
        body.postal_code,
        body.active,
        today,
        today,
        body.brokerage_id,
        body.branch_id,
        body.writing_user_id,
    )
    .execute(&state.db)
    .await
    .map_err(|e| {
        let msg = e.to_string();
        if msg.contains("duplicate key") || msg.contains("unique constraint") {
            AppError::Conflict("Client with this customer code already exists".to_string())
        } else {
            AppError::Database(e)
        }
    })?;

    // Return the created client
    let created = sqlx::query_as::<_, ClientRow>(
        &format!("{} WHERE customer_code = $1", CLIENT_SELECT)
    )
    .bind(&body.customer_code)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut resp = Json(created).into_response();
    *resp.status_mut() = axum::http::StatusCode::CREATED;
    Ok(resp)
}

// ─── PUT /api/clients/:customer_code ────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateClientRequest {
    pub version: Option<i32>,
    pub name: Option<String>,
    pub customer_type: Option<String>,
    pub first_name: Option<String>,
    pub last_name: Option<String>,
    pub first_name_2: Option<String>,
    pub last_name_2: Option<String>,
    pub company_name: Option<String>,
    pub contact: Option<String>,
    pub phone: Option<String>,
    pub email: Option<String>,
    pub phones: Option<Value>,
    pub emails: Option<Value>,
    pub address: Option<String>,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub active: Option<bool>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub writing_user_id: Option<i32>,
}

pub async fn update_client(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(customer_code): Path<String>,
    Json(body): Json<UpdateClientRequest>,
) -> ApiResult<impl IntoResponse> {
    // Load current row
    let current = sqlx::query!(
        "SELECT _version FROM client WHERE customer_code = $1",
        customer_code,
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    // Optimistic locking check
    if let Some(provided_v) = body.version {
        if provided_v != current._version {
            return Err(AppError::VersionConflict {
                current_version: current._version,
                provided_version: provided_v,
            });
        }
    }

    let today = chrono::Utc::now().date_naive();

    // Serialize phones/emails as JSON strings for binding; cast to ::jsonb in SQL
    // so COALESCE sees matching types on both sides (jsonb column vs jsonb param).
    let phones_json = body.phones.as_ref().map(|v| v.to_string());
    let emails_json = body.emails.as_ref().map(|v| v.to_string());

    // Partial update using COALESCE — only update fields that are provided
    sqlx::query(
        r#"UPDATE client SET
               name            = COALESCE($2, name),
               customer_type   = COALESCE($3, customer_type),
               first_name      = COALESCE($4, first_name),
               last_name       = COALESCE($5, last_name),
               first_name_2    = COALESCE($6, first_name_2),
               last_name_2     = COALESCE($7, last_name_2),
               company_name    = COALESCE($8, company_name),
               contact         = COALESCE($9, contact),
               phone           = COALESCE($10, phone),
               email           = COALESCE($11, email),
               phones          = CAST(COALESCE($12::text, phones::text) AS jsonb),
               emails          = CAST(COALESCE($13::text, emails::text) AS jsonb),
               address         = COALESCE($14, address),
               address1        = COALESCE($15, address1),
               address2        = COALESCE($16, address2),
               city            = COALESCE($17, city),
               province        = COALESCE($18, province),
               postal_code     = COALESCE($19, postal_code),
               active          = COALESCE($20, active),
               brokerage_id    = COALESCE($21, brokerage_id),
               branch_id       = COALESCE($22, branch_id),
               writing_user_id = COALESCE($23, writing_user_id),
               updated_at      = $24,
               _version        = _version + 1
           WHERE customer_code = $1"#,
    )
    .bind(&customer_code)
    .bind(&body.name)
    .bind(&body.customer_type)
    .bind(&body.first_name)
    .bind(&body.last_name)
    .bind(&body.first_name_2)
    .bind(&body.last_name_2)
    .bind(&body.company_name)
    .bind(&body.contact)
    .bind(&body.phone)
    .bind(&body.email)
    .bind(phones_json.as_deref())
    .bind(emails_json.as_deref())
    .bind(&body.address)
    .bind(&body.address1)
    .bind(&body.address2)
    .bind(&body.city)
    .bind(&body.province)
    .bind(&body.postal_code)
    .bind(body.active)
    .bind(body.brokerage_id)
    .bind(body.branch_id)
    .bind(body.writing_user_id)
    .bind(today)
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    // Return updated row
    let updated = sqlx::query_as::<_, ClientRow>(
        &format!("{} WHERE customer_code = $1", CLIENT_SELECT)
    )
    .bind(&customer_code)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(updated))
}

// ─── DELETE /api/clients/:customer_code ─────────────────────────────────────

pub async fn delete_client(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(customer_code): Path<String>,
) -> ApiResult<impl IntoResponse> {
    let result = sqlx::query!(
        "DELETE FROM client WHERE customer_code = $1",
        customer_code,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if result.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok((axum::http::StatusCode::NO_CONTENT, ()))
}

// ─── GET /api/clients/:customer_code/todos ───────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct TodoRow {
    pub id: i32,
    pub client_customer_code: Option<String>,
    pub note: String,
    pub description: Option<String>,
    pub priority: String,
    pub category: String,
    pub completed: Option<bool>,
    pub completed_at: Option<NaiveDate>,
    pub completed_by: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
}

pub async fn get_client_todos(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(customer_code): Path<String>,
) -> ApiResult<impl IntoResponse> {
    // Verify client exists
    let exists = sqlx::query_scalar!(
        "SELECT 1 FROM client WHERE customer_code = $1",
        customer_code,
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?;

    if exists.is_none() {
        return Err(AppError::NotFound);
    }

    let todos = sqlx::query_as::<_, TodoRow>(
        "SELECT id, client_customer_code, note, description,
                priority, category, completed, completed_at, completed_by,
                follow_up_date, created_at, updated_at
         FROM todo_items
         WHERE client_customer_code = $1
         ORDER BY follow_up_date ASC NULLS LAST, created_at DESC NULLS LAST"
    )
    .bind(&customer_code)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(todos))
}
