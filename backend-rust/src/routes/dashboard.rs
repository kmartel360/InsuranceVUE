use axum::{
    Json, Router,
    extract::{Query, State},
    routing::get,
};
use chrono::{Datelike, Local};
use rust_decimal::Decimal;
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
        .route("/api/dashboard/stats", get(dashboard_stats))
        .route("/api/dashboard/card-stats", get(card_stats))
        .route(
            "/api/dashboard/cross-sell-opportunities",
            get(cross_sell_opportunities),
        )
        .route("/api/dashboard/vip-clients", get(vip_clients))
}

// ─── /api/dashboard/stats ─────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct StatsParams {
    pub month: Option<String>,
    pub months: Option<String>,
    pub year: Option<String>,
}

#[derive(Debug, sqlx::FromRow)]
struct EventRow {
    transaction_type: Option<String>,
    premium: Option<Decimal>,
    actual_commission: Option<Decimal>,
}

fn stats_from_rows(rows: &[EventRow]) -> Value {
    let mut nbs_premium = Decimal::ZERO;
    let mut nbs_commission = Decimal::ZERO;
    let mut rwl_premium = Decimal::ZERO;
    let mut rwl_commission = Decimal::ZERO;

    for r in rows {
        let premium = r.premium.unwrap_or(Decimal::ZERO);
        let commission = r.actual_commission.unwrap_or(Decimal::ZERO);
        match r.transaction_type.as_deref() {
            Some("NBS") => {
                nbs_premium += premium;
                nbs_commission += commission;
            }
            Some("RWL") => {
                rwl_premium += premium;
                rwl_commission += commission;
            }
            _ => {}
        }
    }

    let total_premium = nbs_premium + rwl_premium;
    let total_commission = nbs_commission + rwl_commission;

    json!({
        "newbusinesspremium":    nbs_premium,
        "newbusinesscommission": nbs_commission,
        "renewalpremium":        rwl_premium,
        "renewalcommission":     rwl_commission,
        "totalpremium":          total_premium,
        "totalcommission":       total_commission,
    })
}

pub async fn dashboard_stats(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<StatsParams>,
) -> ApiResult<Json<Value>> {
    // ── Batch (months=YYYY-MM,YYYY-MM,...) ─────────────────────────────────────
    if let Some(months_str) = params.months {
        let mut result: HashMap<String, Value> = HashMap::new();
        for month in months_str.split(',').map(|s| s.trim().to_string()) {
            let rows: Vec<EventRow> = sqlx::query_as(
                "SELECT transaction_type, premium, actual_commission
                 FROM policy_event WHERE statement_month = $1",
            )
            .bind(&month)
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?;

            let mut entry = stats_from_rows(&rows);
            entry["period"] = Value::String(month.clone());
            result.insert(month, entry);
        }
        return Ok(Json(json!(result)));
    }

    // ── Year (year=YYYY) ───────────────────────────────────────────────────────
    if let Some(ref year_str) = params.year {
        if params.month.is_none() {
            let year: i32 = year_str
                .parse()
                .map_err(|_| AppError::BadRequest("Invalid year format. Use YYYY".into()))?;
            let pattern = format!("{:04}-%", year);
            let rows: Vec<EventRow> = sqlx::query_as(
                "SELECT transaction_type, premium, actual_commission
                 FROM policy_event WHERE statement_month LIKE $1",
            )
            .bind(&pattern)
            .fetch_all(&state.db)
            .await
            .map_err(AppError::Database)?;

            let mut entry = stats_from_rows(&rows);
            entry["period"] = Value::String(format!("year-{}", year));
            return Ok(Json(entry));
        }
    }

    // ── Single month (default: current month) ─────────────────────────────────
    let month_str = if let Some(ref m) = params.month {
        m.clone()
    } else {
        let today = Local::now().date_naive();
        format!("{:04}-{:02}", today.year(), today.month())
    };

    let rows: Vec<EventRow> = sqlx::query_as(
        "SELECT transaction_type, premium, actual_commission
         FROM policy_event WHERE statement_month = $1",
    )
    .bind(&month_str)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut entry = stats_from_rows(&rows);
    entry["period"] = Value::String(month_str);
    Ok(Json(entry))
}

// ─── /api/dashboard/card-stats ────────────────────────────────────────────────

pub async fn card_stats(
    State(state): State<AppState>,
    _user: CurrentUser,
) -> ApiResult<Json<Value>> {
    let total_clients: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM client")
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    let active_clients: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM client WHERE active = true")
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    let total_policies: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM policy")
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    let active_policies: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM policy WHERE is_active = true")
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    let open_activities: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM client_activities WHERE status = 'open'")
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    let overdue_followups: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM client_activities
         WHERE status = 'open' AND follow_up_date < CURRENT_DATE",
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "totalClients":      total_clients,
        "activeClients":     active_clients,
        "totalPolicies":     total_policies,
        "activePolicies":    active_policies,
        "openActivities":    open_activities,
        "overdueFollowups":  overdue_followups,
    })))
}

// ─── /api/dashboard/cross-sell-opportunities ──────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct CrossSellRow {
    customer_code: String,
    name: Option<String>,
    email: Option<String>,
    phone: Option<String>,
    province: Option<String>,
}

pub async fn cross_sell_opportunities(
    State(state): State<AppState>,
    _user: CurrentUser,
) -> ApiResult<Json<Value>> {
    let rows: Vec<CrossSellRow> = sqlx::query_as(
        "SELECT c.customer_code, c.name, c.email, c.phone, c.province
         FROM client c
         INNER JOIN (
             SELECT client_customer_code
             FROM policy
             WHERE is_active = true
             GROUP BY client_customer_code
             HAVING COUNT(*) = 1
         ) p ON p.client_customer_code = c.customer_code
         LIMIT 10",
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = rows
        .into_iter()
        .map(|r| {
            json!({
                "customer_code": r.customer_code,
                "name":          r.name,
                "email":         r.email,
                "phone":         r.phone,
                "province":      r.province,
                "policyCount":   1,
            })
        })
        .collect();

    Ok(Json(json!(data)))
}

// ─── /api/dashboard/vip-clients ───────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct VipRow {
    customer_code: String,
    name: Option<String>,
    email: Option<String>,
    phone: Option<String>,
    province: Option<String>,
    total_premium: Option<Decimal>,
}

pub async fn vip_clients(
    State(state): State<AppState>,
    _user: CurrentUser,
) -> ApiResult<Json<Value>> {
    let rows: Vec<VipRow> = sqlx::query_as(
        "SELECT c.customer_code, c.name, c.email, c.phone, c.province,
                SUM(COALESCE(p.latest_premium, p.premium)) AS total_premium
         FROM policy p
         INNER JOIN client c ON c.customer_code = p.client_customer_code
         WHERE p.is_active = true
         GROUP BY c.customer_code, c.name, c.email, c.phone, c.province
         HAVING SUM(COALESCE(p.latest_premium, p.premium)) > 15000
         ORDER BY total_premium DESC",
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = rows
        .into_iter()
        .map(|r| {
            json!({
                "customer_code":  r.customer_code,
                "name":           r.name,
                "email":          r.email,
                "phone":          r.phone,
                "province":       r.province,
                "totalPremium":   r.total_premium,
            })
        })
        .collect();

    Ok(Json(json!(data)))
}
