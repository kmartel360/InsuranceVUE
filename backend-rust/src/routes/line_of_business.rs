use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::get,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use serde_json::json;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        // Primary paths
        .route(
            "/api/line-of-business",
            get(list_lobs).post(create_lob),
        )
        .route(
            "/api/line-of-business/{id}",
            get(get_lob).put(update_lob).delete(delete_lob),
        )
        // Legacy aliases
        .route(
            "/api/lob",
            get(list_lobs).post(create_lob),
        )
        .route(
            "/api/lob/{id}",
            get(get_lob).put(update_lob).delete(delete_lob),
        )
        // Older /policy-types aliases
        .route(
            "/api/policy-types",
            get(list_lobs).post(create_lob),
        )
        .route(
            "/api/policy-types/{id}",
            get(get_lob).put(update_lob).delete(delete_lob),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct LobRow {
    pub id: i32,
    pub name: String,
    pub commission_rate: Option<Decimal>,
    pub raw_lobs: Option<String>,
    pub is_active: bool,
    pub business_segment: Option<String>,
    pub coverage_type: Option<String>,
}

const LOB_SELECT: &str =
    "SELECT id, name, commission_rate, raw_lobs, is_active, business_segment, coverage_type
     FROM policy_type";

// ─── GET /api/line-of-business ────────────────────────────────────────────────

pub async fn list_lobs(
    State(state): State<AppState>,
    _user: CurrentUser,
) -> ApiResult<Json<Vec<LobRow>>> {
    let rows = sqlx::query_as::<_, LobRow>(&format!("{} WHERE is_active = true ORDER BY name", LOB_SELECT))
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(rows))
}

// ─── GET /api/line-of-business/:id ───────────────────────────────────────────

pub async fn get_lob(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<LobRow>> {
    let row = sqlx::query_as::<_, LobRow>(&format!("{} WHERE id = $1", LOB_SELECT))
        .bind(id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/line-of-business ───────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateLobBody {
    pub name: String,
    pub commission_rate: Option<Decimal>,
    pub raw_lobs: Option<String>,
    pub is_active: Option<bool>,
    pub business_segment: Option<String>,
    pub coverage_type: Option<String>,
}

pub async fn create_lob(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateLobBody>,
) -> ApiResult<(StatusCode, Json<LobRow>)> {
    // Duplicate name check
    let exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM policy_type WHERE LOWER(name) = LOWER($1))",
    )
    .bind(&body.name)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    if exists {
        return Err(AppError::Conflict(format!(
            "A line of business named \"{}\" already exists.",
            body.name
        )));
    }

    let row = sqlx::query_as::<_, LobRow>(
        "INSERT INTO policy_type (name, commission_rate, raw_lobs, is_active, business_segment, coverage_type)
         VALUES ($1, $2, $3, $4, $5, $6)
         RETURNING id, name, commission_rate, raw_lobs, is_active, business_segment, coverage_type",
    )
    .bind(&body.name)
    .bind(body.commission_rate)
    .bind(&body.raw_lobs)
    .bind(body.is_active.unwrap_or(true))
    .bind(&body.business_segment)
    .bind(&body.coverage_type)
    .fetch_one(&state.db)
    .await
    .map_err(|e| {
        let msg = e.to_string();
        if msg.contains("unique") || msg.contains("duplicate") {
            AppError::Conflict(format!(
                "A line of business named \"{}\" already exists.",
                body.name
            ))
        } else {
            AppError::Database(e)
        }
    })?;

    Ok((StatusCode::CREATED, Json(row)))
}

// ─── PUT /api/line-of-business/:id ────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateLobBody {
    pub name: Option<String>,
    pub commission_rate: Option<Decimal>,
    pub raw_lobs: Option<String>,
    pub is_active: Option<bool>,
    pub business_segment: Option<String>,
    pub coverage_type: Option<String>,
}

pub async fn update_lob(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateLobBody>,
) -> ApiResult<Json<LobRow>> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM policy_type WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let mut builder = sqlx::QueryBuilder::<sqlx::Postgres>::new("UPDATE policy_type SET ");
    let mut sep = builder.separated(", ");

    if let Some(ref v) = body.name            { sep.push("name = ");             sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.commission_rate { sep.push("commission_rate = ");  sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.raw_lobs        { sep.push("raw_lobs = ");         sep.push_bind_unseparated(v); }
    if let Some(v)     = body.is_active       { sep.push("is_active = ");        sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.business_segment{ sep.push("business_segment = "); sep.push_bind_unseparated(v); }
    if let Some(ref v) = body.coverage_type   { sep.push("coverage_type = ");    sep.push_bind_unseparated(v); }

    builder.push(" WHERE id = ");
    builder.push_bind(id);
    builder.push(
        " RETURNING id, name, commission_rate, raw_lobs, is_active, business_segment, coverage_type",
    );

    let row = builder
        .build_query_as::<LobRow>()
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(row))
}

// ─── DELETE /api/line-of-business/:id ─────────────────────────────────────────

pub async fn delete_lob(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<serde_json::Value>> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM policy_type WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query!("DELETE FROM policy_type WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({ "message": "Deleted successfully" })))
}
