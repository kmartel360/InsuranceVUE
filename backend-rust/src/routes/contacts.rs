use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post},
};
use chrono::NaiveDate;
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
        .route("/api/contacts", get(list_contacts).post(create_contact))
        .route(
            "/api/contacts/{id}",
            get(get_contact).put(update_contact).delete(delete_contact),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct ContactRow {
    pub id: i32,
    pub name: String,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
    pub created_at: Option<NaiveDate>,
}

const CONTACT_SELECT: &str =
    "SELECT id, name, address1, address2, city, province, postal_code, created_at
     FROM contacts";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize, Default)]
pub struct ListContactsParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
    pub search: Option<String>,
}

// ─── GET /api/contacts ────────────────────────────────────────────────────────

pub async fn list_contacts(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListContactsParams>,
) -> ApiResult<impl IntoResponse> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(50).min(100).max(1);
    let offset = (page - 1) * per_page;

    let mut cnt: QueryBuilder<Postgres> = QueryBuilder::new("SELECT COUNT(*) FROM contacts");
    if let Some(ref s) = params.search {
        cnt.push(" WHERE name ILIKE ").push_bind(format!("%{}%", s));
    }

    let total: i64 = cnt
        .build_query_scalar()
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new(CONTACT_SELECT);
    if let Some(ref s) = params.search {
        qb.push(" WHERE name ILIKE ").push_bind(format!("%{}%", s));
    }
    qb.push(" ORDER BY name ASC");
    qb.push(" LIMIT ").push_bind(per_page);
    qb.push(" OFFSET ").push_bind(offset);

    let rows = qb
        .build_query_as::<ContactRow>()
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({
        "data": rows,
        "pagination": {
            "page":     page,
            "per_page": per_page,
            "total":    total,
            "pages":    (total as f64 / per_page as f64).ceil() as i64,
        }
    })))
}

// ─── GET /api/contacts/:id ────────────────────────────────────────────────────

pub async fn get_contact(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let row = sqlx::query_as::<_, ContactRow>(
        &format!("{} WHERE id = $1", CONTACT_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/contacts ───────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateContactBody {
    pub name: String,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
}

pub async fn create_contact(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateContactBody>,
) -> ApiResult<impl IntoResponse> {
    let id = sqlx::query_scalar::<_, i32>(
        "INSERT INTO contacts (name, address1, address2, city, province, postal_code, created_at)
         VALUES ($1, $2, $3, $4, $5, $6, CURRENT_DATE)
         RETURNING id",
    )
    .bind(&body.name)
    .bind(body.address1.as_deref())
    .bind(body.address2.as_deref())
    .bind(body.city.as_deref())
    .bind(body.province.as_deref())
    .bind(body.postal_code.as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ContactRow>(
        &format!("{} WHERE id = $1", CONTACT_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((StatusCode::CREATED, Json(json!(row))))
}

// ─── PUT /api/contacts/:id ────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateContactBody {
    pub name: Option<String>,
    pub address1: Option<String>,
    pub address2: Option<String>,
    pub city: Option<String>,
    pub province: Option<String>,
    pub postal_code: Option<String>,
}

pub async fn update_contact(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateContactBody>,
) -> ApiResult<impl IntoResponse> {
    let exists: bool = sqlx::query_scalar!("SELECT EXISTS(SELECT 1 FROM contacts WHERE id = $1)", id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?
        .unwrap_or(false);

    if !exists {
        return Err(AppError::NotFound);
    }

    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new("UPDATE contacts SET id = id");

    if let Some(ref v) = body.name {
        qb.push(", name = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.address1 {
        qb.push(", address1 = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.address2 {
        qb.push(", address2 = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.city {
        qb.push(", city = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.province {
        qb.push(", province = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.postal_code {
        qb.push(", postal_code = ").push_bind(v.clone());
    }

    qb.push(" WHERE id = ").push_bind(id);
    qb.build().execute(&state.db).await.map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ContactRow>(
        &format!("{} WHERE id = $1", CONTACT_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!(row)))
}

// ─── DELETE /api/contacts/:id ─────────────────────────────────────────────────

pub async fn delete_contact(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let result = sqlx::query!("DELETE FROM contacts WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if result.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(StatusCode::NO_CONTENT)
}
