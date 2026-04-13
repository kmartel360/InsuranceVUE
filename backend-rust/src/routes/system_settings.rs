use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::get,
};
use chrono::NaiveDateTime;
use serde::Deserialize;
use serde_json::{json, Value};

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/system-settings", get(list_settings))
        .route(
            "/api/system-settings/{id}",
            get(get_setting).put(update_setting),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct SettingRow {
    id: i32,
    key: String,
    value: Option<String>,
    value_type: String,
    category: Option<String>,
    description: Option<String>,
    is_editable: bool,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
}

fn typed_value(value: Option<&str>, value_type: &str) -> Value {
    match value {
        None => Value::Null,
        Some(v) => match value_type {
            "int" => v
                .parse::<i64>()
                .map(Value::from)
                .unwrap_or(Value::Null),
            "float" => v
                .parse::<f64>()
                .map(Value::from)
                .unwrap_or(Value::Null),
            "bool" => json!(matches!(
                v.to_lowercase().as_str(),
                "true" | "1" | "yes"
            )),
            "json" => serde_json::from_str(v).unwrap_or(Value::Null),
            _ => Value::String(v.to_owned()),
        },
    }
}

fn setting_to_json(s: &SettingRow) -> Value {
    let typed = typed_value(s.value.as_deref(), &s.value_type);
    json!({
        "id": s.id,
        "key": s.key,
        "value": typed,
        "raw_value": s.value,
        "value_type": s.value_type,
        "category": s.category,
        "description": s.description,
        "is_editable": s.is_editable,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    })
}

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct SettingsListParams {
    pub category: Option<String>,
    pub grouped: Option<String>,
}

// ─── List settings ────────────────────────────────────────────────────────────

pub async fn list_settings(
    State(state): State<AppState>,
    user: CurrentUser,
    Query(params): Query<SettingsListParams>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let rows = sqlx::query_as::<_, SettingRow>(
        "SELECT id, key, value, value_type, category, description,
                is_editable, created_at, updated_at
         FROM system_settings
         WHERE ($1::text IS NULL OR category = $1)
         ORDER BY category, key",
    )
    .bind(params.category.as_deref())
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total = rows.len();
    let want_grouped = params
        .grouped
        .as_deref()
        .map(|v| v == "true")
        .unwrap_or(params.category.is_none());

    if want_grouped {
        // Group by category into a map
        let mut grouped: std::collections::HashMap<&str, Vec<Value>> =
            std::collections::HashMap::new();
        for row in &rows {
            let cat = row.category.as_deref().unwrap_or("general");
            grouped.entry(cat).or_default().push(setting_to_json(row));
        }
        Ok(Json(json!({
            "success": true,
            "data": grouped,
            "total": total,
        })))
    } else {
        let data: Vec<Value> = rows.iter().map(setting_to_json).collect();
        Ok(Json(json!({
            "success": true,
            "data": data,
            "total": total,
        })))
    }
}

// ─── Get single setting ───────────────────────────────────────────────────────

pub async fn get_setting(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let row = sqlx::query_as::<_, SettingRow>(
        "SELECT id, key, value, value_type, category, description,
                is_editable, created_at, updated_at
         FROM system_settings WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(json!({ "success": true, "setting": setting_to_json(&row) })))
}

// ─── Update setting ───────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateSettingBody {
    pub value: Value,
}

pub async fn update_setting(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateSettingBody>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Fetch current row to check is_editable and value_type
    let current = sqlx::query_as::<_, SettingRow>(
        "SELECT id, key, value, value_type, category, description,
                is_editable, created_at, updated_at
         FROM system_settings WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    if !current.is_editable {
        return Err(AppError::Forbidden);
    }

    // Convert the new value to a storable string based on value_type
    let new_value_str = convert_for_storage(&body.value, &current.value_type)?;

    sqlx::query!(
        "UPDATE system_settings SET value = $1, updated_at = NOW() WHERE id = $2",
        new_value_str,
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    // Re-fetch and return
    let updated = sqlx::query_as::<_, SettingRow>(
        "SELECT id, key, value, value_type, category, description,
                is_editable, created_at, updated_at
         FROM system_settings WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(json!({
        "success": true,
        "setting": setting_to_json(&updated),
        "message": "Setting updated successfully",
    })))
}

// ─── Helper: convert Value → String for storage ───────────────────────────────

fn convert_for_storage(value: &Value, value_type: &str) -> Result<String, AppError> {
    match value_type {
        "int" => {
            let n = value
                .as_i64()
                .or_else(|| value.as_str().and_then(|s| s.parse().ok()))
                .ok_or(AppError::BadRequest("Expected integer value".to_owned()))?;
            Ok(n.to_string())
        }
        "float" => {
            let f = value
                .as_f64()
                .or_else(|| value.as_str().and_then(|s| s.parse().ok()))
                .ok_or(AppError::BadRequest("Expected float value".to_owned()))?;
            Ok(f.to_string())
        }
        "bool" => {
            let b = match value {
                Value::Bool(b) => *b,
                Value::String(s) => {
                    matches!(s.to_lowercase().as_str(), "true" | "1" | "yes")
                }
                Value::Number(n) => n.as_i64().unwrap_or(0) != 0,
                _ => {
                    return Err(AppError::BadRequest(
                        "Expected boolean value".to_owned(),
                    ))
                }
            };
            Ok(b.to_string())
        }
        "json" => Ok(value.to_string()),
        _ => {
            // string: accept string or stringify number/bool
            Ok(value
                .as_str()
                .map(|s| s.to_owned())
                .unwrap_or_else(|| value.to_string()))
        }
    }
}
