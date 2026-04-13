/// Extended user management routes (organizational, commission, targets, branch-access)
/// Basic user CRUD lives in users.rs — this file adds the extended endpoints.
use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{get, post, put},
};
use chrono::{Datelike, Local, NaiveDate};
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
        // Static before dynamic
        .route(
            "/api/users/by-branch/{branch_id}",
            get(get_users_by_branch),
        )
        // Extended per-user routes
        .route(
            "/api/users/{id}/organizational",
            put(update_organizational),
        )
        .route(
            "/api/users/{id}/commission-summary",
            get(get_commission_summary),
        )
        .route("/api/users/{id}/targets", get(get_targets))
        .route(
            "/api/users/{id}/branch-access",
            get(get_branch_access).put(update_branch_access),
        )
}

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CommissionSummaryParams {
    pub period: Option<String>,
    pub year: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct TargetsParams {
    pub year: Option<i32>,
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct UserBriefRow {
    id: i32,
    email: String,
    username: Option<String>,
    active: bool,
    is_admin: bool,
    branch_id: Option<i32>,
    first_name: Option<String>,
    last_name: Option<String>,
}

#[derive(Debug, sqlx::FromRow)]
struct UserOrgRow {
    id: i32,
    brokerage_id: Option<i32>,
    branch_id: Option<i32>,
    user_level: Option<String>,
    department: Option<String>,
    employment_type: Option<String>,
    hire_date: Option<NaiveDate>,
    license_number: Option<String>,
    license_expiry: Option<NaiveDate>,
    license_province: Option<String>,
    can_manage_branches: Option<bool>,
    can_view_all_clients: Option<bool>,
    accessible_branch_ids: Option<serde_json::Value>,
    monthly_target_policies: Option<i32>,
    monthly_target_revenue: Option<Decimal>,
    employee_number: Option<String>,
}

#[derive(Debug, sqlx::FromRow)]
struct CalcRow {
    premium: Option<Decimal>,
    user_amount: Option<Decimal>,
    total_commission: Option<Decimal>,
    transaction_type: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct OrgUpdateBody {
    pub brokerage_id: Option<i32>,
    pub branch_id: Option<i32>,
    pub user_level: Option<String>,
    pub department: Option<String>,
    pub employment_type: Option<String>,
    pub hire_date: Option<NaiveDate>,
    pub termination_date: Option<NaiveDate>,
    pub employee_number: Option<String>,
    pub reports_to_user_id: Option<i32>,
    pub license_number: Option<String>,
    pub license_expiry: Option<NaiveDate>,
    pub license_province: Option<String>,
    pub base_salary: Option<Decimal>,
    pub default_commission_structure_id: Option<i32>,
    pub can_manage_branches: Option<bool>,
    pub can_view_all_clients: Option<bool>,
    pub accessible_branch_ids: Option<serde_json::Value>,
    pub monthly_target_policies: Option<i32>,
    pub monthly_target_revenue: Option<Decimal>,
}

#[derive(Debug, Deserialize)]
pub struct BranchAccessBody {
    pub accessible_branch_ids: Option<serde_json::Value>,
    pub can_view_all_clients: Option<bool>,
}

// ─── GET /api/users/by-branch/{branch_id} ────────────────────────────────────

pub async fn get_users_by_branch(
    State(state): State<AppState>,
    Path(branch_id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let rows = sqlx::query_as::<_, UserBriefRow>(
        "SELECT u.id, u.email, u.username, u.active, u.is_admin, u.branch_id,
                pi.first_name, pi.last_name
         FROM users u
         LEFT JOIN LATERAL (
             SELECT first_name, last_name FROM personal_info
             WHERE user_id = u.id ORDER BY id ASC LIMIT 1
         ) pi ON true
         WHERE u.branch_id = $1 AND u.active = TRUE
         ORDER BY pi.last_name ASC NULLS LAST, u.email ASC",
    )
    .bind(branch_id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let users: Vec<Value> = rows
        .iter()
        .map(|u| {
            json!({
                "id": u.id,
                "email": u.email,
                "username": u.username,
                "active": u.active,
                "is_admin": u.is_admin,
                "branch_id": u.branch_id,
                "first_name": u.first_name,
                "last_name": u.last_name,
            })
        })
        .collect();

    Ok(Json(json!({ "users": users })))
}

// ─── PUT /api/users/{id}/organizational ──────────────────────────────────────

pub async fn update_organizational(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(user_id): Path<i32>,
    Json(body): Json<OrgUpdateBody>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    // Verify user exists
    let exists: bool = sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM users WHERE id = $1)")
        .bind(user_id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    // Build dynamic SET clause — only update provided fields
    let mut sets: Vec<String> = Vec::new();
    let mut idx: i32 = 1;
    macro_rules! maybe_set {
        ($field:expr, $val:expr) => {
            if $val.is_some() {
                sets.push(format!("{} = ${}", $field, idx));
                idx += 1;
            }
        };
    }
    maybe_set!("brokerage_id", body.brokerage_id);
    maybe_set!("branch_id", body.branch_id);
    maybe_set!("user_level", body.user_level.as_ref());
    maybe_set!("department", body.department.as_ref());
    maybe_set!("employment_type", body.employment_type.as_ref());
    maybe_set!("hire_date", body.hire_date);
    maybe_set!("termination_date", body.termination_date);
    maybe_set!("employee_number", body.employee_number.as_ref());
    maybe_set!("reports_to_user_id", body.reports_to_user_id);
    maybe_set!("license_number", body.license_number.as_ref());
    maybe_set!("license_expiry", body.license_expiry);
    maybe_set!("license_province", body.license_province.as_ref());
    maybe_set!("base_salary", body.base_salary);
    maybe_set!("default_commission_structure_id", body.default_commission_structure_id);
    maybe_set!("can_manage_branches", body.can_manage_branches);
    maybe_set!("can_view_all_clients", body.can_view_all_clients);
    maybe_set!("accessible_branch_ids", body.accessible_branch_ids.as_ref());
    maybe_set!("monthly_target_policies", body.monthly_target_policies);
    maybe_set!("monthly_target_revenue", body.monthly_target_revenue);

    if sets.is_empty() {
        return Err(AppError::BadRequest("No fields to update".into()));
    }

    let where_idx = idx;
    let sql = format!(
        "UPDATE users SET {} WHERE id = ${}",
        sets.join(", "),
        where_idx
    );

    let mut q = sqlx::query(&sql);
    if let Some(v) = body.brokerage_id { q = q.bind(v); }
    if let Some(v) = body.branch_id { q = q.bind(v); }
    if let Some(v) = body.user_level.as_ref() { q = q.bind(v); }
    if let Some(v) = body.department.as_ref() { q = q.bind(v); }
    if let Some(v) = body.employment_type.as_ref() { q = q.bind(v); }
    if let Some(v) = body.hire_date { q = q.bind(v); }
    if let Some(v) = body.termination_date { q = q.bind(v); }
    if let Some(v) = body.employee_number.as_ref() { q = q.bind(v); }
    if let Some(v) = body.reports_to_user_id { q = q.bind(v); }
    if let Some(v) = body.license_number.as_ref() { q = q.bind(v); }
    if let Some(v) = body.license_expiry { q = q.bind(v); }
    if let Some(v) = body.license_province.as_ref() { q = q.bind(v); }
    if let Some(v) = body.base_salary { q = q.bind(v); }
    if let Some(v) = body.default_commission_structure_id { q = q.bind(v); }
    if let Some(v) = body.can_manage_branches { q = q.bind(v); }
    if let Some(v) = body.can_view_all_clients { q = q.bind(v); }
    if let Some(v) = body.accessible_branch_ids.as_ref() { q = q.bind(v); }
    if let Some(v) = body.monthly_target_policies { q = q.bind(v); }
    if let Some(v) = body.monthly_target_revenue { q = q.bind(v); }
    q = q.bind(user_id);

    q.execute(&state.db).await.map_err(AppError::Database)?;

    let updated = sqlx::query_as::<_, UserOrgRow>(
        "SELECT id, brokerage_id, branch_id, user_level, department, employment_type,
                hire_date, license_number, license_expiry, license_province,
                can_manage_branches, can_view_all_clients, accessible_branch_ids,
                monthly_target_policies, monthly_target_revenue, employee_number
         FROM users WHERE id = $1",
    )
    .bind(user_id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "message": "User organizational details updated successfully",
        "user": {
            "id": updated.id,
            "brokerage_id": updated.brokerage_id,
            "branch_id": updated.branch_id,
            "user_level": updated.user_level,
            "department": updated.department,
            "employment_type": updated.employment_type,
            "hire_date": updated.hire_date,
            "license_number": updated.license_number,
            "license_expiry": updated.license_expiry,
            "license_province": updated.license_province,
            "can_manage_branches": updated.can_manage_branches,
            "can_view_all_clients": updated.can_view_all_clients,
            "accessible_branch_ids": updated.accessible_branch_ids,
            "monthly_target_policies": updated.monthly_target_policies,
            "monthly_target_revenue": updated.monthly_target_revenue,
            "employee_number": updated.employee_number,
        }
    })))
}

// ─── GET /api/users/{id}/commission-summary ───────────────────────────────────

pub async fn get_commission_summary(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(user_id): Path<i32>,
    Query(params): Query<CommissionSummaryParams>,
) -> ApiResult<Json<Value>> {
    // Allow own data; admins can see all
    if !current_user.is_admin && current_user.id != user_id {
        return Err(AppError::Forbidden);
    }

    let exists: bool = sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM users WHERE id = $1)")
        .bind(user_id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let today = Local::now();
    let (period_filter, period_display, is_year) = if let Some(year) = params.year {
        (format!("{year}-%"), year.to_string(), true)
    } else {
        let p = params
            .period
            .unwrap_or_else(|| today.format("%Y-%m").to_string());
        let display = p.clone();
        (p, display, false)
    };

    let rows = sqlx::query_as::<_, CalcRow>(
        "SELECT cc.premium, cc.user_amount, cc.total_commission, pe.transaction_type
         FROM commission_calculation cc
         JOIN policy_event pe ON cc.policy_event_id = pe.id
         WHERE cc.calculated_by = $1
           AND pe.statement_month LIKE $2",
    )
    .bind(user_id)
    .bind(format!("{period_filter}%"))
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_policies = rows.len() as i64;
    let total_premium: Decimal = rows.iter().map(|r| r.premium.unwrap_or(Decimal::ZERO)).sum();
    let agent_share: Decimal = rows.iter().map(|r| r.user_amount.unwrap_or(Decimal::ZERO)).sum();
    let total_commission: Decimal = rows.iter().map(|r| r.total_commission.unwrap_or(Decimal::ZERO)).sum();

    let mut by_tx: std::collections::HashMap<String, i64> = std::collections::HashMap::new();
    for row in &rows {
        if let Some(tx) = &row.transaction_type {
            *by_tx.entry(tx.clone()).or_insert(0) += 1;
        }
    }

    // YTD if showing monthly
    let (ytd_total, ytd_policies) = if !is_year {
        let ytd_year = period_display.split('-').next().unwrap_or("").to_string();
        if !ytd_year.is_empty() {
            let ytd_rows = sqlx::query_as::<_, CalcRow>(
                "SELECT cc.premium, cc.user_amount, cc.total_commission, pe.transaction_type
                 FROM commission_calculation cc
                 JOIN policy_event pe ON cc.policy_event_id = pe.id
                 WHERE cc.calculated_by = $1
                   AND pe.statement_month LIKE $2",
            )
            .bind(user_id)
            .bind(format!("{ytd_year}-%"))
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?;

            let ytd_tot: Decimal = ytd_rows.iter().map(|r| r.user_amount.unwrap_or(Decimal::ZERO)).sum();
            (ytd_tot, ytd_rows.len() as i64)
        } else {
            (Decimal::ZERO, 0i64)
        }
    } else {
        (Decimal::ZERO, 0i64)
    };

    // Fetch user targets
    #[derive(Debug, sqlx::FromRow)]
    struct TargetFields {
        monthly_target_policies: Option<i32>,
        monthly_target_revenue: Option<Decimal>,
    }
    let target = sqlx::query_as::<_, TargetFields>(
        "SELECT monthly_target_policies, monthly_target_revenue FROM users WHERE id = $1",
    )
    .bind(user_id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let monthly_target = if target.monthly_target_policies.is_some()
        || target.monthly_target_revenue.is_some()
    {
        let ach_policies = target.monthly_target_policies.and_then(|tp| {
            if tp > 0 {
                Some((total_policies as f64 / tp as f64 * 100.0 * 10.0).round() / 10.0)
            } else {
                None
            }
        });
        let ach_revenue = target.monthly_target_revenue.and_then(|tr| {
            if tr > Decimal::ZERO {
                let r = (total_premium / tr * Decimal::from(1000)).round() / Decimal::from(10);
                Some(r)
            } else {
                None
            }
        });
        json!({
            "target_policies": target.monthly_target_policies,
            "target_revenue": target.monthly_target_revenue,
            "achievement_policies": ach_policies,
            "achievement_revenue": ach_revenue,
        })
    } else {
        Value::Null
    };

    let avg_commission = if total_policies > 0 {
        agent_share / Decimal::from(total_policies)
    } else {
        Decimal::ZERO
    };

    Ok(Json(json!({
        "success": true,
        "user_id": user_id,
        "period": period_display,
        "summary": {
            "total_policies": total_policies,
            "by_transaction_type": by_tx,
            "total_premium": total_premium,
            "total_commission_earned": total_commission,
            "agent_share": agent_share,
            "average_commission_per_policy": avg_commission,
            "ytd_total": ytd_total,
            "ytd_policies": ytd_policies,
        },
        "monthly_target": monthly_target,
    })))
}

// ─── GET /api/users/{id}/targets ──────────────────────────────────────────────

pub async fn get_targets(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(user_id): Path<i32>,
    Query(params): Query<TargetsParams>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin && current_user.id != user_id {
        return Err(AppError::Forbidden);
    }

    #[derive(Debug, sqlx::FromRow)]
    struct TargetRow {
        monthly_target_policies: Option<i32>,
        monthly_target_revenue: Option<Decimal>,
    }
    let target = sqlx::query_as::<_, TargetRow>(
        "SELECT monthly_target_policies, monthly_target_revenue FROM users WHERE id = $1",
    )
    .bind(user_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let now = Local::now();
    let year = params.year.unwrap_or(now.year());
    let months_passed = if year == now.year() { now.month() as i32 } else { 12 };

    let mut performance: serde_json::Map<String, Value> = serde_json::Map::new();
    let mut ytd_policies = 0i64;
    let mut ytd_revenue = Decimal::ZERO;

    for month in 1u32..=12 {
        let period = format!("{year}-{month:02}");
        let calcs = sqlx::query_as::<_, CalcRow>(
            "SELECT cc.premium, cc.user_amount, cc.total_commission, pe.transaction_type
             FROM commission_calculation cc
             JOIN policy_event pe ON cc.policy_event_id = pe.id
             WHERE cc.calculated_by = $1 AND pe.statement_month = $2",
        )
        .bind(user_id)
        .bind(&period)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

        let mp = calcs.len() as i64;
        let mr: Decimal = calcs.iter().map(|c| c.premium.unwrap_or(Decimal::ZERO)).sum();
        ytd_policies += mp;
        ytd_revenue += mr;

        let month_name = chrono::NaiveDate::from_ymd_opt(year, month, 1)
            .map(|d| d.format("%b").to_string())
            .unwrap_or_default();

        let ach_policies = target.monthly_target_policies.and_then(|tp| {
            if tp > 0 { Some((mp as f64 / tp as f64 * 100.0 * 10.0).round() / 10.0) } else { None }
        });
        let ach_revenue = target.monthly_target_revenue.and_then(|tr| {
            if tr > Decimal::ZERO {
                Some((f64::try_from(mr).unwrap_or(0.0) / f64::try_from(tr).unwrap_or(1.0) * 100.0 * 10.0).round() / 10.0)
            } else { None }
        });

        performance.insert(month_name, json!({
            "policies": mp,
            "revenue": mr,
            "target_policies": target.monthly_target_policies,
            "target_revenue": target.monthly_target_revenue,
            "achievement_policies": ach_policies,
            "achievement_revenue": ach_revenue,
        }));
    }

    let target_policies_ytd = target.monthly_target_policies.unwrap_or(0) as i64 * months_passed as i64;
    let target_revenue_ytd = target.monthly_target_revenue.unwrap_or(Decimal::ZERO)
        * Decimal::from(months_passed);

    let ach_pol_ytd = if target_policies_ytd > 0 {
        Some((ytd_policies as f64 / target_policies_ytd as f64 * 100.0 * 10.0).round() / 10.0)
    } else { None };
    let ach_rev_ytd = if target_revenue_ytd > Decimal::ZERO {
        Some((f64::try_from(ytd_revenue).unwrap_or(0.0) / f64::try_from(target_revenue_ytd).unwrap_or(1.0) * 100.0 * 10.0).round() / 10.0)
    } else { None };

    Ok(Json(json!({
        "success": true,
        "user_id": user_id,
        "year": year,
        "targets": {
            "monthly_target_policies": target.monthly_target_policies,
            "monthly_target_revenue": target.monthly_target_revenue,
        },
        "performance": performance,
        "ytd_summary": {
            "total_policies": ytd_policies,
            "total_revenue": ytd_revenue,
            "target_policies": target_policies_ytd,
            "target_revenue": target_revenue_ytd,
            "achievement_policies": ach_pol_ytd,
            "achievement_revenue": ach_rev_ytd,
        },
    })))
}

// ─── GET /api/users/{id}/branch-access ────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct BranchAccessRow {
    branch_id: Option<i32>,
    can_manage_branches: Option<bool>,
    can_view_all_clients: Option<bool>,
    accessible_branch_ids: Option<serde_json::Value>,
}

pub async fn get_branch_access(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(user_id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin && current_user.id != user_id {
        return Err(AppError::Forbidden);
    }

    let row = sqlx::query_as::<_, BranchAccessRow>(
        "SELECT branch_id, can_manage_branches, can_view_all_clients, accessible_branch_ids
         FROM users WHERE id = $1",
    )
    .bind(user_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let accessible = row.accessible_branch_ids.clone().unwrap_or_else(|| {
        if let Some(bid) = row.branch_id {
            json!([bid])
        } else {
            json!([])
        }
    });

    Ok(Json(json!({
        "success": true,
        "user_id": user_id,
        "primary_branch_id": row.branch_id,
        "can_manage_branches": row.can_manage_branches.unwrap_or(false),
        "can_view_all_clients": row.can_view_all_clients.unwrap_or(false),
        "accessible_branches": accessible,
    })))
}

// ─── PUT /api/users/{id}/branch-access ────────────────────────────────────────

pub async fn update_branch_access(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(user_id): Path<i32>,
    Json(body): Json<BranchAccessBody>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    let exists: bool = sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM users WHERE id = $1)")
        .bind(user_id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query(
        "UPDATE users
         SET accessible_branch_ids = COALESCE($1, accessible_branch_ids),
             can_view_all_clients  = COALESCE($2, can_view_all_clients)
         WHERE id = $3",
    )
    .bind(body.accessible_branch_ids)
    .bind(body.can_view_all_clients)
    .bind(user_id)
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "message": "Branch access updated successfully",
    })))
}
