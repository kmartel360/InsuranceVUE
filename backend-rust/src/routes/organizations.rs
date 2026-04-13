use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{delete, get, post, put},
};
use chrono::{NaiveDate, NaiveDateTime};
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
        // ── Brokerages ────────────────────────────────────────────────────
        .route(
            "/api/organizations/brokerages",
            get(list_brokerages).post(create_brokerage),
        )
        .route(
            "/api/organizations/brokerages/{id}",
            get(get_brokerage).put(update_brokerage).delete(delete_brokerage),
        )
        // ── Branches ──────────────────────────────────────────────────────
        .route(
            "/api/organizations/branches",
            get(list_branches).post(create_branch),
        )
        .route(
            "/api/organizations/branches/{id}",
            get(get_branch).put(update_branch).delete(delete_branch),
        )
        // ── Brokerage agreements (per branch) ─────────────────────────────
        .route(
            "/api/organizations/branches/{bid}/agreements/brokerage",
            post(create_brokerage_agreement),
        )
        .route(
            "/api/organizations/branches/{bid}/agreements/brokerage/{aid}",
            put(update_brokerage_agreement).delete(delete_brokerage_agreement),
        )
        // ── User commission agreements (per branch) ───────────────────────
        .route(
            "/api/organizations/branches/{bid}/agreements/users",
            post(create_user_agreement),
        )
        .route(
            "/api/organizations/branches/{bid}/agreements/users/{aid}",
            put(update_user_agreement).delete(delete_user_agreement),
        )
        // ── User assignment to branches ───────────────────────────────────
        // Static route BEFORE /{uid} dynamic
        .route(
            "/api/organizations/users/unassigned",
            get(get_unassigned_users),
        )
        .route(
            "/api/organizations/users/{uid}/commission-agreements",
            get(get_user_commission_agreements),
        )
        .route(
            "/api/organizations/branches/{bid}/users/{uid}/assign",
            post(assign_user_to_branch),
        )
        .route(
            "/api/organizations/branches/{bid}/users/{uid}/remove",
            delete(remove_user_from_branch),
        )
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct BrokerageRow {
    id: i32,
    name: String,
    legal_name: Option<String>,
    tax_id: Option<String>,
    address_line1: Option<String>,
    address_line2: Option<String>,
    city: Option<String>,
    province: Option<String>,
    postal_code: Option<String>,
    phone: Option<String>,
    email: Option<String>,
    website: Option<String>,
    is_active: bool,
    created_at: Option<NaiveDateTime>,
}

fn brokerage_to_json(b: &BrokerageRow) -> Value {
    json!({
        "id": b.id,
        "name": b.name,
        // "code" is not a DB column — frontend may use name or office_code elsewhere
        "code": Value::Null,
        "legal_name": b.legal_name,
        "tax_id": b.tax_id,
        "address": b.address_line1,   // alias for frontend interface
        "address_line1": b.address_line1,
        "address_line2": b.address_line2,
        "city": b.city,
        "province": b.province,
        "postal_code": b.postal_code,
        "phone": b.phone,
        "email": b.email,
        "website": b.website,
        "is_active": b.is_active,
        "created_at": b.created_at,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct BranchRow {
    id: i32,
    brokerage_id: i32,
    office_code: String,
    name: String,
    address1: Option<String>,
    address2: Option<String>,
    city: Option<String>,
    province: Option<String>,
    postal_code: Option<String>,
    phone: Option<String>,
    email: Option<String>,
    manager_user_id: Option<i32>,
    commission_structure_id: Option<i32>,
    branch_type: String,
    parent_branch_id: Option<i32>,
    is_active: bool,
    created_at: Option<NaiveDate>,
}

fn branch_to_json(b: &BranchRow) -> Value {
    json!({
        "id": b.id,
        "brokerage_id": b.brokerage_id,
        "office_code": b.office_code,
        "code": b.office_code,          // alias for frontend interface
        "name": b.name,
        "address1": b.address1,
        "address2": b.address2,
        "city": b.city,
        "province": b.province,
        "postal_code": b.postal_code,
        "phone": b.phone,
        "email": b.email,
        "manager_user_id": b.manager_user_id,
        "commission_structure_id": b.commission_structure_id,
        "branch_type": b.branch_type,
        "parent_branch_id": b.parent_branch_id,
        "is_active": b.is_active,
        "created_at": b.created_at,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct BrokerageAgreementRow {
    id: i32,
    brokerage_id: i32,
    branch_id: i32,
    transaction_type: String,
    brokerage_percentage: Decimal,
    effective_date: Option<NaiveDate>,
    end_date: Option<NaiveDate>,
    is_active: bool,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
}

fn brokerage_agreement_to_json(a: &BrokerageAgreementRow) -> Value {
    let branch_pct = Decimal::from(100) - a.brokerage_percentage;
    json!({
        "id": a.id,
        "brokerage_id": a.brokerage_id,
        "branch_id": a.branch_id,
        "transaction_type": a.transaction_type,
        "brokerage_percentage": a.brokerage_percentage,
        "branch_percentage": branch_pct,
        "effective_date": a.effective_date,
        "end_date": a.end_date,
        "is_active": a.is_active,
        "notes": a.notes,
        "created_at": a.created_at,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct UserAgreementRow {
    id: i32,
    branch_id: i32,
    user_id: i32,
    transaction_type: String,
    user_percentage: Decimal,
    effective_date: Option<NaiveDate>,
    end_date: Option<NaiveDate>,
    is_active: bool,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
    // from joined user/personal_info
    username: Option<String>,
    user_email: Option<String>,
    first_name: Option<String>,
    last_name: Option<String>,
}

fn user_agreement_to_json(a: &UserAgreementRow) -> Value {
    json!({
        "id": a.id,
        "branch_id": a.branch_id,
        "user_id": a.user_id,
        "transaction_type": a.transaction_type,
        "user_percentage": a.user_percentage,
        "effective_date": a.effective_date,
        "end_date": a.end_date,
        "is_active": a.is_active,
        "notes": a.notes,
        "created_at": a.created_at,
        "user": {
            "id": a.user_id,
            "username": a.username,
            "email": a.user_email,
            "first_name": a.first_name,
            "last_name": a.last_name,
        },
    })
}

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct BrokerageListParams {
    pub search: Option<String>,
    pub is_active: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct BranchListParams {
    pub search: Option<String>,
    pub is_active: Option<String>,
    pub brokerage_id: Option<i32>,
}

// ═══════════════════════════════════════════════════════════════════════════════
// BROKERAGE ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

pub async fn list_brokerages(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<BrokerageListParams>,
) -> ApiResult<Json<Value>> {
    let search = params.search.map(|s| format!("%{}%", s));
    let is_active: Option<bool> = match params.is_active.as_deref() {
        Some("true") => Some(true),
        Some("false") => Some(false),
        _ => None,
    };

    let brokerages = sqlx::query_as::<_, BrokerageRow>(
        "SELECT id, name, legal_name, tax_id, address_line1, address_line2,
                city, province, postal_code, phone, email, website,
                is_active, created_at
         FROM brokerages
         WHERE ($1::text IS NULL OR name ILIKE $1 OR legal_name ILIKE $1)
           AND ($2::bool IS NULL OR is_active = $2)
         ORDER BY name",
    )
    .bind(&search)
    .bind(is_active)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = brokerages.iter().map(brokerage_to_json).collect();
    let count = data.len();
    Ok(Json(json!({ "success": true, "brokerages": data, "count": count })))
}

pub async fn create_brokerage(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let name = body["name"]
        .as_str()
        .ok_or(AppError::BadRequest("name is required".to_owned()))?
        .to_owned();

    let address = body.get("address").or_else(|| body.get("address_line1"))
        .and_then(|v| v.as_str()).map(|s| s.to_owned());

    let id: i32 = sqlx::query_scalar!(
        "INSERT INTO brokerages (name, legal_name, tax_id, address_line1, address_line2,
                                  city, province, postal_code, phone, email, website, is_active)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
         RETURNING id",
        name,
        body["legal_name"].as_str(),
        body["tax_id"].as_str(),
        address,
        body["address_line2"].as_str(),
        body["city"].as_str(),
        body["province"].as_str(),
        body["postal_code"].as_str(),
        body["phone"].as_str(),
        body["email"].as_str(),
        body["website"].as_str(),
        body["is_active"].as_bool().unwrap_or(true),
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_brokerage_row(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({ "success": true, "brokerage": brokerage_to_json(&row), "message": "Brokerage created successfully" })))
}

pub async fn get_brokerage(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = fetch_brokerage_row(&state.db, id).await?.ok_or(AppError::NotFound)?;

    let total_branches: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM branches WHERE brokerage_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);

    let active_branches: i64 = sqlx::query_scalar!(
        "SELECT COUNT(*) FROM branches WHERE brokerage_id = $1 AND is_active = true",
        id
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?
    .unwrap_or(0);

    let total_users: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM users WHERE brokerage_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);

    let active_users: i64 = sqlx::query_scalar!(
        "SELECT COUNT(*) FROM users WHERE brokerage_id = $1 AND active = true",
        id
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?
    .unwrap_or(0);

    Ok(Json(json!({
        "success": true,
        "brokerage": brokerage_to_json(&row),
        "stats": {
            "total_branches": total_branches,
            "active_branches": active_branches,
            "total_users": total_users,
            "active_users": active_users,
        }
    })))
}

pub async fn update_brokerage(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM brokerages WHERE id = $1)",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let address = body.get("address").or_else(|| body.get("address_line1"))
        .and_then(|v| v.as_str()).map(|s| s.to_owned());

    sqlx::query!(
        "UPDATE brokerages SET
            name          = COALESCE($1,  name),
            legal_name    = COALESCE($2,  legal_name),
            tax_id        = COALESCE($3,  tax_id),
            address_line1 = COALESCE($4,  address_line1),
            address_line2 = COALESCE($5,  address_line2),
            city          = COALESCE($6,  city),
            province      = COALESCE($7,  province),
            postal_code   = COALESCE($8,  postal_code),
            phone         = COALESCE($9,  phone),
            email         = COALESCE($10, email),
            website       = COALESCE($11, website),
            is_active     = COALESCE($12, is_active),
            updated_at    = NOW()
         WHERE id = $13",
        body["name"].as_str(),
        body["legal_name"].as_str(),
        body["tax_id"].as_str(),
        address,
        body["address_line2"].as_str(),
        body["city"].as_str(),
        body["province"].as_str(),
        body["postal_code"].as_str(),
        body["phone"].as_str(),
        body["email"].as_str(),
        body["website"].as_str(),
        body["is_active"].as_bool(),
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_brokerage_row(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({ "success": true, "brokerage": brokerage_to_json(&row), "message": "Brokerage updated successfully" })))
}

pub async fn delete_brokerage(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let branch_count: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM branches WHERE brokerage_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);
    if branch_count > 0 {
        return Err(AppError::BadRequest(format!(
            "Cannot delete brokerage with {branch_count} branches. Delete branches first."
        )));
    }

    let user_count: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM users WHERE brokerage_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);
    if user_count > 0 {
        return Err(AppError::BadRequest(format!(
            "Cannot delete brokerage with {user_count} users. Reassign users first."
        )));
    }

    let deleted = sqlx::query!("DELETE FROM brokerages WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Brokerage deleted successfully" })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// BRANCH ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

pub async fn list_branches(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<BranchListParams>,
) -> ApiResult<Json<Value>> {
    let search = params.search.map(|s| format!("%{}%", s));
    let is_active: Option<bool> = match params.is_active.as_deref() {
        Some("true") => Some(true),
        Some("false") => Some(false),
        _ => None,
    };

    let branches = sqlx::query_as::<_, BranchRow>(
        "SELECT id, brokerage_id, office_code, name, address1, address2,
                city, province, postal_code, phone, email,
                manager_user_id, commission_structure_id,
                branch_type, parent_branch_id, is_active, created_at
         FROM branches
         WHERE ($1::text IS NULL OR name ILIKE $1 OR office_code ILIKE $1)
           AND ($2::bool IS NULL OR is_active = $2)
           AND ($3::int  IS NULL OR brokerage_id = $3)
         ORDER BY name",
    )
    .bind(&search)
    .bind(is_active)
    .bind(params.brokerage_id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = branches.iter().map(branch_to_json).collect();
    let count = data.len();
    Ok(Json(json!({ "success": true, "branches": data, "count": count })))
}

pub async fn create_branch(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let brokerage_id = body["brokerage_id"]
        .as_i64()
        .ok_or(AppError::BadRequest("brokerage_id is required".to_owned()))? as i32;

    let office_code = body["office_code"]
        .as_str()
        .ok_or(AppError::BadRequest("office_code is required".to_owned()))?
        .to_owned();

    let name = body["name"]
        .as_str()
        .ok_or(AppError::BadRequest("name is required".to_owned()))?
        .to_owned();

    // Check duplicate office_code
    let dup = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM branches WHERE office_code = $1)",
    )
    .bind(&office_code)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if dup {
        return Err(AppError::Conflict(format!(
            "Branch with office code '{office_code}' already exists"
        )));
    }

    // Verify brokerage exists
    let brok_exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM brokerages WHERE id = $1)",
    )
    .bind(brokerage_id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if !brok_exists {
        return Err(AppError::NotFound);
    }

    let id: i32 = sqlx::query_scalar!(
        "INSERT INTO branches (brokerage_id, office_code, name, address1, address2,
                               city, province, postal_code, phone, email,
                               manager_user_id, branch_type, is_active)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
         RETURNING id",
        brokerage_id,
        office_code,
        name,
        body["address1"].as_str().or_else(|| body["address_line1"].as_str()),
        body["address2"].as_str().or_else(|| body["address_line2"].as_str()),
        body["city"].as_str(),
        body["province"].as_str(),
        body["postal_code"].as_str(),
        body["phone"].as_str(),
        body["email"].as_str(),
        body["manager_user_id"].as_i64().map(|v| v as i32),
        body["branch_type"].as_str().unwrap_or("standard"),
        body["is_active"].as_bool().unwrap_or(true),
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_branch_row(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({ "success": true, "branch": branch_to_json(&row), "message": "Branch created successfully" })))
}

pub async fn get_branch(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let branch = fetch_branch_row(&state.db, id).await?.ok_or(AppError::NotFound)?;
    let brokerage = fetch_brokerage_row(&state.db, branch.brokerage_id)
        .await?
        .ok_or(AppError::NotFound)?;

    // Stats
    let total_users: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM users WHERE branch_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);

    let active_users: i64 = sqlx::query_scalar!(
        "SELECT COUNT(*) FROM users WHERE branch_id = $1 AND active = true",
        id
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?
    .unwrap_or(0);

    let total_policies: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM policy WHERE branch_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);

    let current_month = chrono::Local::now().format("%Y-%m").to_string();
    let monthly_premium: Option<Decimal> = sqlx::query_scalar(
        "SELECT COALESCE(SUM(pe.premium), 0)
         FROM policy_event pe
         INNER JOIN policy p ON p.id = pe.policy_id
         WHERE p.branch_id = $1 AND pe.statement_month = $2",
    )
    .bind(id)
    .bind(&current_month)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    // Users in this branch with name and primary role
    #[derive(Debug, sqlx::FromRow)]
    struct BranchUserRow {
        id: i32,
        username: Option<String>,
        email: String,
        active: bool,
        first_name: Option<String>,
        last_name: Option<String>,
        employee_number: Option<String>,
        license_number: Option<String>,
        license_expiry: Option<NaiveDate>,
        primary_role: Option<String>,
    }

    let branch_users = sqlx::query_as::<_, BranchUserRow>(
        "SELECT u.id, u.username, u.email, u.active,
                u.employee_number, u.license_number, u.license_expiry,
                pi.first_name, pi.last_name,
                (SELECT r.name FROM roles_users ru
                 INNER JOIN roles r ON r.id = ru.role_id
                 WHERE ru.user_id = u.id ORDER BY ru.role_id ASC LIMIT 1) AS primary_role
         FROM users u
         LEFT JOIN LATERAL (
             SELECT first_name, last_name FROM personal_info
             WHERE user_id = u.id ORDER BY id ASC LIMIT 1
         ) pi ON true
         WHERE u.branch_id = $1
         ORDER BY u.email",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let users_json: Vec<Value> = branch_users
        .iter()
        .map(|u| {
            json!({
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "first_name": u.first_name,
                "last_name": u.last_name,
                "full_name": format!(
                    "{} {}",
                    u.first_name.as_deref().unwrap_or(""),
                    u.last_name.as_deref().unwrap_or("")
                ).trim().to_owned(),
                "role": u.primary_role.as_deref().unwrap_or("Agent"),
                "is_active": u.active,
                "employee_number": u.employee_number,
                "license_number": u.license_number,
                "license_expiry": u.license_expiry,
            })
        })
        .collect();

    // Brokerage agreements
    let brok_agreements = sqlx::query_as::<_, BrokerageAgreementRow>(
        "SELECT id, brokerage_id, branch_id, transaction_type, brokerage_percentage,
                effective_date, end_date, is_active, notes, created_at
         FROM brokerage_branch_agreements
         WHERE branch_id = $1
         ORDER BY transaction_type, effective_date DESC",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    // User commission agreements
    let user_agreements = sqlx::query_as::<_, UserAgreementRow>(
        "SELECT ua.id, ua.branch_id, ua.user_id, ua.transaction_type, ua.user_percentage,
                ua.effective_date, ua.end_date, ua.is_active, ua.notes, ua.created_at,
                u.username, u.email AS user_email,
                pi.first_name, pi.last_name
         FROM user_commission_agreements ua
         INNER JOIN users u ON u.id = ua.user_id
         LEFT JOIN LATERAL (
             SELECT first_name, last_name FROM personal_info
             WHERE user_id = ua.user_id ORDER BY id ASC LIMIT 1
         ) pi ON true
         WHERE ua.branch_id = $1
         ORDER BY ua.user_id, ua.transaction_type",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "branch": branch_to_json(&branch),
        "brokerage": brokerage_to_json(&brokerage),
        "users": users_json,
        "stats": {
            "total_users": total_users,
            "active_users": active_users,
            "total_policies": total_policies,
            "monthly_premium": monthly_premium.map(|d| d.to_string()).unwrap_or_else(|| "0".to_owned()),
        },
        "brokerage_agreements": brok_agreements.iter().map(brokerage_agreement_to_json).collect::<Vec<_>>(),
        "user_agreements": user_agreements.iter().map(user_agreement_to_json).collect::<Vec<_>>(),
    })))
}

pub async fn update_branch(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let exists =
        sqlx::query_scalar::<_, bool>("SELECT EXISTS(SELECT 1 FROM branches WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query!(
        "UPDATE branches SET
            name          = COALESCE($1,  name),
            office_code   = COALESCE($2,  office_code),
            address1      = COALESCE($3,  address1),
            address2      = COALESCE($4,  address2),
            city          = COALESCE($5,  city),
            province      = COALESCE($6,  province),
            postal_code   = COALESCE($7,  postal_code),
            phone         = COALESCE($8,  phone),
            email         = COALESCE($9,  email),
            manager_user_id = COALESCE($10, manager_user_id),
            is_active     = COALESCE($11, is_active),
            updated_at    = CURRENT_DATE
         WHERE id = $12",
        body["name"].as_str(),
        body["office_code"].as_str(),
        body["address1"].as_str().or_else(|| body["address_line1"].as_str()),
        body["address2"].as_str().or_else(|| body["address_line2"].as_str()),
        body["city"].as_str(),
        body["province"].as_str(),
        body["postal_code"].as_str(),
        body["phone"].as_str(),
        body["email"].as_str(),
        body["manager_user_id"].as_i64().map(|v| v as i32),
        body["is_active"].as_bool(),
        id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = fetch_branch_row(&state.db, id).await?.ok_or(AppError::NotFound)?;
    Ok(Json(json!({ "success": true, "branch": branch_to_json(&row), "message": "Branch updated successfully" })))
}

pub async fn delete_branch(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let user_count: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM users WHERE branch_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);
    if user_count > 0 {
        return Err(AppError::BadRequest(format!(
            "Cannot delete branch with {user_count} users. Reassign users first."
        )));
    }

    let child_count: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM branches WHERE parent_branch_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);
    if child_count > 0 {
        return Err(AppError::BadRequest(format!(
            "Cannot delete branch with {child_count} child branches."
        )));
    }

    let policy_count: i64 =
        sqlx::query_scalar!("SELECT COUNT(*) FROM policy WHERE branch_id = $1", id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?
            .unwrap_or(0);
    if policy_count > 0 {
        return Err(AppError::BadRequest(format!(
            "Cannot delete branch with {policy_count} linked policies."
        )));
    }

    let deleted = sqlx::query!("DELETE FROM branches WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Branch deleted successfully" })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// BROKERAGE AGREEMENT ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

#[derive(Debug, Deserialize)]
pub struct BrokerageAgreementBody {
    pub transaction_type: String,
    pub brokerage_percentage: Decimal,
    pub effective_date: Option<NaiveDate>,
    pub end_date: Option<NaiveDate>,
    pub notes: Option<String>,
    pub is_active: Option<bool>,
}

pub async fn create_brokerage_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(bid): Path<i32>,
    Json(body): Json<BrokerageAgreementBody>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Get brokerage_id from branch
    let branch = fetch_branch_row(&state.db, bid).await?.ok_or(AppError::NotFound)?;

    sqlx::query!(
        "INSERT INTO brokerage_branch_agreements
            (brokerage_id, branch_id, transaction_type, brokerage_percentage,
             effective_date, end_date, is_active, notes, created_by)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)",
        branch.brokerage_id,
        bid,
        body.transaction_type,
        body.brokerage_percentage,
        body.effective_date,
        body.end_date,
        body.is_active.unwrap_or(true),
        body.notes,
        user.id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "message": "Brokerage agreement created" })))
}

pub async fn update_brokerage_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((bid, aid)): Path<(i32, i32)>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let updated = sqlx::query!(
        "UPDATE brokerage_branch_agreements SET
            brokerage_percentage = COALESCE($1, brokerage_percentage),
            effective_date = COALESCE($2, effective_date),
            end_date = $3,
            is_active = COALESCE($4, is_active),
            notes = COALESCE($5, notes)
         WHERE id = $6 AND branch_id = $7",
        body["brokerage_percentage"]
            .as_f64()
            .map(|v| Decimal::try_from(v).ok())
            .flatten(),
        body["effective_date"].as_str().and_then(|s| s.parse::<NaiveDate>().ok()),
        body["end_date"].as_str().and_then(|s| s.parse::<NaiveDate>().ok()),
        body["is_active"].as_bool(),
        body["notes"].as_str(),
        aid,
        bid,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Brokerage agreement updated" })))
}

pub async fn delete_brokerage_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((bid, aid)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let deleted = sqlx::query!(
        "DELETE FROM brokerage_branch_agreements WHERE id = $1 AND branch_id = $2",
        aid,
        bid,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Brokerage agreement deleted" })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// USER COMMISSION AGREEMENT ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

#[derive(Debug, Deserialize)]
pub struct UserAgreementBody {
    pub user_id: i32,
    pub transaction_type: String,
    pub user_percentage: Decimal,
    pub effective_date: Option<NaiveDate>,
    pub end_date: Option<NaiveDate>,
    pub notes: Option<String>,
    pub is_active: Option<bool>,
}

pub async fn create_user_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(bid): Path<i32>,
    Json(body): Json<UserAgreementBody>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Verify branch exists
    let branch_exists =
        sqlx::query_scalar::<_, bool>("SELECT EXISTS(SELECT 1 FROM branches WHERE id = $1)")
            .bind(bid)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !branch_exists {
        return Err(AppError::NotFound);
    }

    sqlx::query!(
        "INSERT INTO user_commission_agreements
            (branch_id, user_id, transaction_type, user_percentage,
             effective_date, end_date, is_active, notes, created_by)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)",
        bid,
        body.user_id,
        body.transaction_type,
        body.user_percentage,
        body.effective_date,
        body.end_date,
        body.is_active.unwrap_or(true),
        body.notes,
        user.id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "message": "User commission agreement created" })))
}

pub async fn update_user_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((bid, aid)): Path<(i32, i32)>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let updated = sqlx::query!(
        "UPDATE user_commission_agreements SET
            user_percentage = COALESCE($1, user_percentage),
            effective_date  = COALESCE($2, effective_date),
            end_date        = $3,
            is_active       = COALESCE($4, is_active),
            notes           = COALESCE($5, notes)
         WHERE id = $6 AND branch_id = $7",
        body["user_percentage"]
            .as_f64()
            .map(|v| Decimal::try_from(v).ok())
            .flatten(),
        body["effective_date"].as_str().and_then(|s| s.parse::<NaiveDate>().ok()),
        body["end_date"].as_str().and_then(|s| s.parse::<NaiveDate>().ok()),
        body["is_active"].as_bool(),
        body["notes"].as_str(),
        aid,
        bid,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "User commission agreement updated" })))
}

pub async fn delete_user_agreement(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((bid, aid)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let deleted = sqlx::query!(
        "DELETE FROM user_commission_agreements WHERE id = $1 AND branch_id = $2",
        aid,
        bid,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "User commission agreement deleted" })))
}

// ═══════════════════════════════════════════════════════════════════════════════
// USER BRANCH ASSIGNMENT
// ═══════════════════════════════════════════════════════════════════════════════

pub async fn get_unassigned_users(
    State(state): State<AppState>,
    _user: CurrentUser,
) -> ApiResult<Json<Value>> {
    #[derive(Debug, sqlx::FromRow)]
    struct UnassignedRow {
        id: i32,
        username: Option<String>,
        email: String,
        first_name: Option<String>,
        last_name: Option<String>,
    }

    let rows = sqlx::query_as::<_, UnassignedRow>(
        "SELECT u.id, u.username, u.email, pi.first_name, pi.last_name
         FROM users u
         LEFT JOIN LATERAL (
             SELECT first_name, last_name FROM personal_info
             WHERE user_id = u.id ORDER BY id ASC LIMIT 1
         ) pi ON true
         WHERE u.branch_id IS NULL AND u.active = true
         ORDER BY u.email",
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let users: Vec<Value> = rows
        .iter()
        .map(|r| {
            json!({
                "id": r.id,
                "username": r.username,
                "email": r.email,
                "full_name": format!(
                    "{} {}",
                    r.first_name.as_deref().unwrap_or(""),
                    r.last_name.as_deref().unwrap_or("")
                ).trim().to_owned(),
            })
        })
        .collect();

    Ok(Json(json!({ "users": users })))
}

pub async fn assign_user_to_branch(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((bid, uid)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let updated = sqlx::query!(
        "UPDATE users SET branch_id = $1 WHERE id = $2",
        bid,
        uid,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "User assigned to branch" })))
}

pub async fn remove_user_from_branch(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((bid, uid)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    if !user.is_admin {
        return Err(AppError::Forbidden);
    }

    let updated = sqlx::query!(
        "UPDATE users SET branch_id = NULL WHERE id = $1 AND branch_id = $2",
        uid,
        bid,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "User removed from branch" })))
}

pub async fn get_user_commission_agreements(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(uid): Path<i32>,
    Query(params): Query<std::collections::HashMap<String, String>>,
) -> ApiResult<Json<Value>> {
    let all_branches = params.get("all_branches").map(|v| v == "true").unwrap_or(false);

    let sql = if all_branches {
        "SELECT ua.id, ua.branch_id, ua.user_id, ua.transaction_type, ua.user_percentage,
                ua.effective_date, ua.end_date, ua.is_active, ua.notes, ua.created_at,
                u.username, u.email AS user_email,
                pi.first_name, pi.last_name
         FROM user_commission_agreements ua
         INNER JOIN users u ON u.id = ua.user_id
         LEFT JOIN LATERAL (
             SELECT first_name, last_name FROM personal_info
             WHERE user_id = ua.user_id ORDER BY id ASC LIMIT 1
         ) pi ON true
         WHERE ua.user_id = $1
         ORDER BY ua.transaction_type"
    } else {
        "SELECT ua.id, ua.branch_id, ua.user_id, ua.transaction_type, ua.user_percentage,
                ua.effective_date, ua.end_date, ua.is_active, ua.notes, ua.created_at,
                u.username, u.email AS user_email,
                pi.first_name, pi.last_name
         FROM user_commission_agreements ua
         INNER JOIN users u ON u.id = ua.user_id
         LEFT JOIN LATERAL (
             SELECT first_name, last_name FROM personal_info
             WHERE user_id = ua.user_id ORDER BY id ASC LIMIT 1
         ) pi ON true
         WHERE ua.user_id = $1 AND ua.is_active = true
         ORDER BY ua.transaction_type"
    };

    let rows = sqlx::query_as::<_, UserAgreementRow>(sql)
        .bind(uid)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let agreements: Vec<Value> = rows.iter().map(user_agreement_to_json).collect();
    Ok(Json(json!({ "agreements": agreements })))
}

// ─── Private helpers ──────────────────────────────────────────────────────────

async fn fetch_brokerage_row(
    db: &sqlx::PgPool,
    id: i32,
) -> Result<Option<BrokerageRow>, AppError> {
    sqlx::query_as::<_, BrokerageRow>(
        "SELECT id, name, legal_name, tax_id, address_line1, address_line2,
                city, province, postal_code, phone, email, website,
                is_active, created_at
         FROM brokerages WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)
}

async fn fetch_branch_row(db: &sqlx::PgPool, id: i32) -> Result<Option<BranchRow>, AppError> {
    sqlx::query_as::<_, BranchRow>(
        "SELECT id, brokerage_id, office_code, name, address1, address2,
                city, province, postal_code, phone, email,
                manager_user_id, commission_structure_id,
                branch_type, parent_branch_id, is_active, created_at
         FROM branches WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)
}
