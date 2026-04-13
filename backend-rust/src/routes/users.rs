use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{get, post},
};
use chrono::{NaiveDate, NaiveDateTime};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::HashMap;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        // Static routes BEFORE dynamic /{id}
        .route("/api/users/me", get(get_me).put(update_me))
        .route("/api/users/roles", get(list_roles))
        // Collection
        .route("/api/users", get(list_users).post(create_user))
        // Dynamic routes
        .route(
            "/api/users/{id}",
            get(get_user).put(update_user).delete(delete_user),
        )
        .route("/api/users/{id}/reset-password", post(admin_reset_password))
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct UserRow {
    id: i32,
    email: String,
    username: Option<String>,
    active: bool,
    is_admin: bool,
    confirmed_at: Option<NaiveDateTime>,
    created_at: Option<NaiveDate>,
    brokerage_id: Option<i32>,
    branch_id: Option<i32>,
    user_level: Option<String>,
    department: Option<String>,
    employment_type: Option<String>,
    employee_number: Option<String>,
    hire_date: Option<NaiveDate>,
    license_number: Option<String>,
    license_expiry: Option<NaiveDate>,
    license_province: Option<String>,
    // From personal_info lateral join
    first_name: Option<String>,
    middle_name: Option<String>,
    last_name: Option<String>,
}

#[derive(Debug, sqlx::FromRow)]
struct RoleRow {
    user_id: i32,
    role_id: i32,
    role_name: String,
    role_description: Option<String>,
}

/// Base SELECT with lateral subquery for personal_info (handles non-unique user_id)
const USER_SELECT: &str = "
    SELECT u.id, u.email, u.username, u.active, u.is_admin,
           u.confirmed_at, u.created_at,
           u.brokerage_id, u.branch_id, u.user_level, u.department,
           u.employment_type, u.employee_number, u.hire_date,
           u.license_number, u.license_expiry, u.license_province,
           pi.first_name, pi.middle_name, pi.last_name
    FROM users u
    LEFT JOIN LATERAL (
        SELECT first_name, middle_name, last_name
        FROM personal_info WHERE user_id = u.id ORDER BY id ASC LIMIT 1
    ) pi ON true";

fn user_to_json(u: &UserRow, roles: &[Value]) -> Value {
    json!({
        "id": u.id,
        "email": u.email,
        "username": u.username,
        "active": u.active,
        "is_admin": u.is_admin,
        "confirmed_at": u.confirmed_at,
        "created_at": u.created_at,
        "brokerage_id": u.brokerage_id,
        "branch_id": u.branch_id,
        "user_level": u.user_level,
        "department": u.department,
        "employment_type": u.employment_type,
        "employee_number": u.employee_number,
        "hire_date": u.hire_date,
        "license_number": u.license_number,
        "license_expiry": u.license_expiry,
        "license_province": u.license_province,
        "first_name": u.first_name,
        "middle_name": u.middle_name,
        "last_name": u.last_name,
        "personal_info": {
            "first_name": u.first_name,
            "middle_name": u.middle_name,
            "last_name": u.last_name,
        },
        "roles": roles,
    })
}

/// Bulk-fetch roles for a list of user IDs, return HashMap<user_id, Vec<role JSON>>
async fn fetch_roles_map(
    db: &sqlx::PgPool,
    user_ids: &[i32],
) -> Result<HashMap<i32, Vec<Value>>, AppError> {
    if user_ids.is_empty() {
        return Ok(HashMap::new());
    }
    let rows = sqlx::query_as::<_, RoleRow>(
        "SELECT ru.user_id, r.id AS role_id, r.name AS role_name, r.description AS role_description
         FROM roles_users ru
         INNER JOIN roles r ON r.id = ru.role_id
         WHERE ru.user_id = ANY($1)",
    )
    .bind(user_ids)
    .fetch_all(db)
    .await
    .map_err(AppError::Database)?;

    let mut map: HashMap<i32, Vec<Value>> = HashMap::new();
    for row in rows {
        map.entry(row.user_id).or_default().push(json!({
            "id": row.role_id,
            "name": row.role_name,
            "description": row.role_description,
        }));
    }
    Ok(map)
}

/// Upsert personal_info for a user (handles non-unique user_id in table)
async fn upsert_personal_info(
    db: &sqlx::PgPool,
    user_id: i32,
    first_name: Option<&str>,
    middle_name: Option<&str>,
    last_name: Option<&str>,
) -> Result<(), AppError> {
    let updated = sqlx::query!(
        "UPDATE personal_info
         SET first_name = COALESCE($1, first_name),
             middle_name = COALESCE($2, middle_name),
             last_name = COALESCE($3, last_name)
         WHERE user_id = $4
           AND id = (SELECT id FROM personal_info WHERE user_id = $4 ORDER BY id ASC LIMIT 1)",
        first_name,
        middle_name,
        last_name,
        user_id,
    )
    .execute(db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        sqlx::query!(
            "INSERT INTO personal_info (user_id, first_name, middle_name, last_name)
             VALUES ($1, $2, $3, $4)",
            user_id,
            first_name,
            middle_name,
            last_name,
        )
        .execute(db)
        .await
        .map_err(AppError::Database)?;
    }
    Ok(())
}

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListUsersParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
    pub search: Option<String>,
    pub active: Option<String>,
    pub brokerage_id: Option<i32>,
}

// ─── GET /api/users/me ────────────────────────────────────────────────────────

pub async fn get_me(
    State(state): State<AppState>,
    user: CurrentUser,
) -> ApiResult<Json<Value>> {
    let row = sqlx::query_as::<_, UserRow>(&format!("{USER_SELECT} WHERE u.id = $1"))
        .bind(user.id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::NotFound)?;

    let roles_map = fetch_roles_map(&state.db, &[row.id]).await?;
    let roles = roles_map.get(&row.id).cloned().unwrap_or_default();
    Ok(Json(user_to_json(&row, &roles)))
}

// ─── PUT /api/users/me ────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateMeBody {
    pub email: Option<String>,
    pub username: Option<String>,
    pub first_name: Option<String>,
    pub middle_name: Option<String>,
    pub last_name: Option<String>,
}

pub async fn update_me(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<UpdateMeBody>,
) -> ApiResult<Json<Value>> {
    if let Some(ref email) = body.email {
        let exists = sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS(SELECT 1 FROM users WHERE LOWER(email) = LOWER($1) AND id != $2)",
        )
        .bind(email)
        .bind(user.id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
        if exists {
            return Err(AppError::Conflict("Email already in use".to_owned()));
        }
    }

    if body.email.is_some() || body.username.is_some() {
        sqlx::query!(
            "UPDATE users SET
                email    = COALESCE($1, email),
                username = COALESCE($2, username)
             WHERE id = $3",
            body.email,
            body.username,
            user.id,
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;
    }

    if body.first_name.is_some() || body.middle_name.is_some() || body.last_name.is_some() {
        upsert_personal_info(
            &state.db,
            user.id,
            body.first_name.as_deref(),
            body.middle_name.as_deref(),
            body.last_name.as_deref(),
        )
        .await?;
    }

    let row = sqlx::query_as::<_, UserRow>(&format!("{USER_SELECT} WHERE u.id = $1"))
        .bind(user.id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::NotFound)?;

    let roles_map = fetch_roles_map(&state.db, &[row.id]).await?;
    let roles = roles_map.get(&row.id).cloned().unwrap_or_default();
    Ok(Json(user_to_json(&row, &roles)))
}

// ─── GET /api/users/roles ─────────────────────────────────────────────────────

pub async fn list_roles(
    State(state): State<AppState>,
    user: CurrentUser,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }
    let roles = sqlx::query!(
        "SELECT id, name, description FROM roles ORDER BY name"
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = roles
        .into_iter()
        .map(|r| {
            json!({
                "id": r.id,
                "name": r.name,
                "description": r.description,
            })
        })
        .collect();

    Ok(Json(json!({ "data": data })))
}

// ─── GET /api/users ───────────────────────────────────────────────────────────

pub async fn list_users(
    State(state): State<AppState>,
    user: CurrentUser,
    Query(params): Query<ListUsersParams>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(50).clamp(1, 500);
    let offset = (page - 1) * per_page;

    // Build optional filter values (NULL means "no filter" in SQL)
    let search = params.search.map(|s| format!("%{}%", s));
    let active_filter: Option<bool> = match params.active.as_deref() {
        Some("true") | Some("1") => Some(true),
        Some("false") | Some("0") => Some(false),
        _ => None,
    };

    let filter_sql = "
        WHERE ($1::text IS NULL OR u.email ILIKE $1 OR u.username ILIKE $1)
          AND ($2::bool IS NULL OR u.active = $2)
          AND ($3::int IS NULL OR u.brokerage_id = $3)";

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM users u {filter_sql}"
    ))
    .bind(&search)
    .bind(active_filter)
    .bind(params.brokerage_id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let users = sqlx::query_as::<_, UserRow>(&format!(
        "{USER_SELECT} {filter_sql} ORDER BY u.created_at DESC LIMIT $4 OFFSET $5"
    ))
    .bind(&search)
    .bind(active_filter)
    .bind(params.brokerage_id)
    .bind(per_page)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let user_ids: Vec<i32> = users.iter().map(|u| u.id).collect();
    let roles_map = fetch_roles_map(&state.db, &user_ids).await?;

    let data: Vec<Value> = users
        .iter()
        .map(|u| {
            let roles = roles_map.get(&u.id).cloned().unwrap_or_default();
            user_to_json(u, &roles)
        })
        .collect();

    Ok(Json(json!({
        "data": data,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) / per_page,
    })))
}

// ─── GET /api/users/{id} ──────────────────────────────────────────────────────

pub async fn get_user(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    // Admin can see anyone; non-admin can only see their own record
    if !user.is_admin && user.id != id {
        return Err(AppError::Forbidden);
    }

    let row = sqlx::query_as::<_, UserRow>(&format!("{USER_SELECT} WHERE u.id = $1"))
        .bind(id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::NotFound)?;

    let roles_map = fetch_roles_map(&state.db, &[row.id]).await?;
    let roles = roles_map.get(&row.id).cloned().unwrap_or_default();
    Ok(Json(json!({ "data": user_to_json(&row, &roles) })))
}

// ─── POST /api/users ──────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateUserBody {
    pub email: String,
    pub password: String,
    pub username: Option<String>,
    pub active: Option<bool>,
    pub is_admin: Option<bool>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub user_level: Option<String>,
    pub department: Option<String>,
    pub employment_type: Option<String>,
    pub employee_number: Option<String>,
    pub hire_date: Option<NaiveDate>,
    pub license_number: Option<String>,
    pub license_expiry: Option<NaiveDate>,
    pub license_province: Option<String>,
    pub first_name: Option<String>,
    pub middle_name: Option<String>,
    pub last_name: Option<String>,
    pub role_ids: Option<Vec<i32>>,
}

pub async fn create_user(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<CreateUserBody>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Check email uniqueness
    let email_exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM users WHERE LOWER(email) = LOWER($1))",
    )
    .bind(&body.email)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if email_exists {
        return Err(AppError::Conflict("Email already exists".to_owned()));
    }

    // Check username uniqueness
    if let Some(ref uname) = body.username {
        let uname_exists = sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS(SELECT 1 FROM users WHERE username = $1)",
        )
        .bind(uname)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
        if uname_exists {
            return Err(AppError::Conflict("Username already exists".to_owned()));
        }
    }

    let hashed = hash_password(&body.password)
        .map_err(|e| AppError::Internal(anyhow::anyhow!("Hashing failed: {e}")))?;

    let new_id: i32 = sqlx::query_scalar!(
        "INSERT INTO users (email, password, username, active, is_admin, confirmed_at,
                            brokerage_id, branch_id, user_level, department,
                            employment_type, employee_number, hire_date,
                            license_number, license_expiry, license_province)
         VALUES ($1, $2, $3, $4, $5, NOW(), $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
         RETURNING id",
        body.email,
        hashed,
        body.username,
        body.active.unwrap_or(true),
        body.is_admin.unwrap_or(false),
        body.brokerage_id,
        body.branch_id,
        body.user_level,
        body.department,
        body.employment_type,
        body.employee_number,
        body.hire_date,
        body.license_number,
        body.license_expiry,
        body.license_province,
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    // Insert personal_info if name fields present
    if body.first_name.is_some() || body.last_name.is_some() {
        upsert_personal_info(
            &state.db,
            new_id,
            body.first_name.as_deref(),
            body.middle_name.as_deref(),
            body.last_name.as_deref(),
        )
        .await?;
    }

    // Assign roles
    if let Some(ref role_ids) = body.role_ids {
        if !role_ids.is_empty() {
            for rid in role_ids {
                sqlx::query!(
                    "INSERT INTO roles_users (user_id, role_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
                    new_id,
                    rid,
                )
                .execute(&state.db)
                .await
                .map_err(AppError::Database)?;
            }
        }
    }

    let row = sqlx::query_as::<_, UserRow>(&format!("{USER_SELECT} WHERE u.id = $1"))
        .bind(new_id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::NotFound)?;

    let roles_map = fetch_roles_map(&state.db, &[row.id]).await?;
    let roles = roles_map.get(&row.id).cloned().unwrap_or_default();

    Ok(Json(json!({
        "message": "User created successfully",
        "data": user_to_json(&row, &roles),
    })))
}

// ─── PUT /api/users/{id} ──────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateUserBody {
    pub email: Option<String>,
    pub username: Option<String>,
    pub active: Option<bool>,
    pub is_admin: Option<bool>,
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub user_level: Option<String>,
    pub department: Option<String>,
    pub employment_type: Option<String>,
    pub employee_number: Option<String>,
    pub hire_date: Option<NaiveDate>,
    pub license_number: Option<String>,
    pub license_expiry: Option<NaiveDate>,
    pub license_province: Option<String>,
    pub first_name: Option<String>,
    pub middle_name: Option<String>,
    pub last_name: Option<String>,
    pub role_ids: Option<Vec<i32>>,
}

pub async fn update_user(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateUserBody>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Verify user exists
    let exists = sqlx::query_scalar::<_, bool>("SELECT EXISTS(SELECT 1 FROM users WHERE id = $1)")
        .bind(id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    // Check email uniqueness
    if let Some(ref email) = body.email {
        let email_exists = sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS(SELECT 1 FROM users WHERE LOWER(email) = LOWER($1) AND id != $2)",
        )
        .bind(email)
        .bind(id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
        if email_exists {
            return Err(AppError::Conflict("Email already exists".to_owned()));
        }
    }

    // Check username uniqueness
    if let Some(ref uname) = body.username {
        if !uname.is_empty() {
            let uname_exists = sqlx::query_scalar::<_, bool>(
                "SELECT EXISTS(SELECT 1 FROM users WHERE username = $1 AND id != $2)",
            )
            .bind(uname)
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
            if uname_exists {
                return Err(AppError::Conflict("Username already exists".to_owned()));
            }
        }
    }

    sqlx::query!(
        "UPDATE users SET
            email             = COALESCE($1,  email),
            username          = COALESCE($2,  username),
            active            = COALESCE($3,  active),
            is_admin          = COALESCE($4,  is_admin),
            brokerage_id      = COALESCE($5,  brokerage_id),
            branch_id         = COALESCE($6,  branch_id),
            user_level        = COALESCE($7,  user_level),
            department        = COALESCE($8,  department),
            employment_type   = COALESCE($9,  employment_type),
            employee_number   = COALESCE($10, employee_number),
            hire_date         = COALESCE($11, hire_date),
            license_number    = COALESCE($12, license_number),
            license_expiry    = COALESCE($13, license_expiry),
            license_province  = COALESCE($14, license_province)
         WHERE id = $15",
        body.email,
        body.username,
        body.active,
        body.is_admin,
        body.brokerage_id,
        body.branch_id,
        body.user_level,
        body.department,
        body.employment_type,
        body.employee_number,
        body.hire_date,
        body.license_number,
        body.license_expiry,
        body.license_province,
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    // Update personal_info
    if body.first_name.is_some() || body.middle_name.is_some() || body.last_name.is_some() {
        upsert_personal_info(
            &state.db,
            id,
            body.first_name.as_deref(),
            body.middle_name.as_deref(),
            body.last_name.as_deref(),
        )
        .await?;
    }

    // Replace roles if provided
    if let Some(ref role_ids) = body.role_ids {
        sqlx::query!("DELETE FROM roles_users WHERE user_id = $1", id)
            .execute(&state.db)
            .await
            .map_err(AppError::Database)?;
        for rid in role_ids {
            sqlx::query!(
                "INSERT INTO roles_users (user_id, role_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
                id,
                rid,
            )
            .execute(&state.db)
            .await
            .map_err(AppError::Database)?;
        }
    }

    let row = sqlx::query_as::<_, UserRow>(&format!("{USER_SELECT} WHERE u.id = $1"))
        .bind(id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::NotFound)?;

    let roles_map = fetch_roles_map(&state.db, &[row.id]).await?;
    let roles = roles_map.get(&row.id).cloned().unwrap_or_default();

    Ok(Json(json!({
        "message": "User updated successfully",
        "data": user_to_json(&row, &roles),
    })))
}

// ─── DELETE /api/users/{id} ───────────────────────────────────────────────────

pub async fn delete_user(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }
    if user.id == id {
        return Err(AppError::BadRequest("Cannot delete your own account".to_owned()));
    }

    let deleted = sqlx::query!("DELETE FROM users WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "User deleted successfully" })))
}

// ─── POST /api/users/{id}/reset-password ─────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ResetPasswordBody {
    pub new_password: String,
}

pub async fn admin_reset_password(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<ResetPasswordBody>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let hashed = hash_password(&body.new_password)
        .map_err(|e| AppError::Internal(anyhow::anyhow!("Hashing failed: {e}")))?;

    let updated = sqlx::query!("UPDATE users SET password = $1 WHERE id = $2", hashed, id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Password reset successfully" })))
}

// ─── Private helpers ──────────────────────────────────────────────────────────

fn hash_password(password: &str) -> Result<String, argon2::password_hash::Error> {
    use argon2::{Argon2, PasswordHasher, password_hash::SaltString};
    let salt = SaltString::generate(&mut rand::thread_rng());
    Ok(Argon2::default()
        .hash_password(password.as_bytes(), &salt)?
        .to_string())
}
