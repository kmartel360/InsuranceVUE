use axum::{
    Json, Router,
    extract::{Query, State},
    routing::get,
};
use chrono::{Datelike, Local, NaiveDate};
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
        // Static child routes BEFORE sibling dynamic routes
        .route(
            "/api/analytics/earnings/month-details",
            get(get_month_earnings_details),
        )
        .route("/api/analytics/book-of-business", get(get_book_of_business))
        .route("/api/analytics/earnings", get(get_earnings))
        .route("/api/analytics/retention-rate", get(get_retention_rate))
        .route("/api/analytics/policy-growth", get(get_policy_growth))
        .route("/api/analytics/avg-policy-value", get(get_avg_policy_value))
        .route("/api/analytics/client-acquisition", get(get_client_acquisition))
        .route(
            "/api/analytics/customer-type-breakdown",
            get(get_customer_type_breakdown),
        )
        .route(
            "/api/analytics/top-insurance-companies",
            get(get_top_insurance_companies),
        )
}

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct BookOfBusinessParams {
    pub active_only: Option<String>,
    pub include_unassigned: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct EarningsParams {
    pub fiscal_year: Option<i32>,
    pub group_by: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct MonthDetailsParams {
    pub month: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct TopCompaniesParams {
    pub limit: Option<i64>,
}

// ─── /api/analytics/book-of-business ──────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct BobCompanyRow {
    company_id: Option<i32>,
    company_name: Option<String>,
    policy_count: Option<i64>,
    total_premium: Option<Decimal>,
    total_commission: Option<Decimal>,
}

#[derive(Debug, sqlx::FromRow)]
struct BobLobRow {
    company_id: Option<i32>,
    lob_name: Option<String>,
    lob_count: Option<i64>,
    lob_premium: Option<Decimal>,
    lob_commission: Option<Decimal>,
}

#[derive(Debug, sqlx::FromRow)]
struct BobSegmentRow {
    business_segment: Option<String>,
    policy_count: Option<i64>,
    total_premium: Option<Decimal>,
    total_commission: Option<Decimal>,
}

#[derive(Debug, sqlx::FromRow)]
struct UnassignedRow {
    policy_count: Option<i64>,
    total_premium: Option<Decimal>,
    total_commission: Option<Decimal>,
}

pub async fn get_book_of_business(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Query(params): Query<BookOfBusinessParams>,
) -> ApiResult<Json<Value>> {
    let active_only = params
        .active_only
        .as_deref()
        .map(|v| v != "false")
        .unwrap_or(true);
    let include_unassigned = params
        .include_unassigned
        .as_deref()
        .map(|v| v != "false")
        .unwrap_or(true);

    let today = Local::now().date_naive();
    let twelve_months_ago = today
        .checked_sub_months(chrono::Months::new(12))
        .unwrap_or(today);

    let writing_user_id = current_user.id;

    // Commission subquery: sum user_amount per policy
    // Company-level aggregation
    let active_filter_sql = if active_only {
        "AND (p.expiry_date >= $4 OR p.expiry_date IS NULL)"
    } else {
        ""
    };

    let company_sql = format!(
        "SELECT ic.id AS company_id, ic.name AS company_name,
                COUNT(p.id) AS policy_count,
                COALESCE(SUM(COALESCE(p.latest_premium, p.premium)), 0) AS total_premium,
                COALESCE(SUM(COALESCE(cc_agg.user_commission, 0)), 0) AS total_commission
         FROM insurance_company ic
         JOIN policy p ON ic.id = p.insurance_company_id
         LEFT JOIN (
             SELECT policy_id, SUM(user_amount) AS user_commission
             FROM commission_calculation
             GROUP BY policy_id
         ) cc_agg ON cc_agg.policy_id = p.id
         WHERE p.is_active = TRUE
           AND p.issued_at IS NOT NULL
           AND p.start_date <= $1
           AND p.writing_user_id = $2
           AND (p.expiry_date >= $3 OR p.expiry_date IS NULL)
           {active_filter_sql}
         GROUP BY ic.id, ic.name
         ORDER BY ic.name"
    );

    let company_rows = sqlx::query_as::<_, BobCompanyRow>(&company_sql)
        .bind(today)
        .bind(writing_user_id)
        .bind(twelve_months_ago)
        .bind(today)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let mut companies: HashMap<Option<i32>, Value> = HashMap::new();
    for row in &company_rows {
        companies.insert(
            row.company_id,
            json!({
                "id": row.company_id,
                "name": row.company_name,
                "policy_count": row.policy_count.unwrap_or(0),
                "total_premium": row.total_premium.unwrap_or(Decimal::ZERO),
                "total_commission": row.total_commission.unwrap_or(Decimal::ZERO),
                "lines_of_business": []
            }),
        );
    }

    // LOB breakdown per company
    let lob_sql = format!(
        "SELECT p.insurance_company_id AS company_id,
                pt.name AS lob_name,
                COUNT(p.id) AS lob_count,
                COALESCE(SUM(COALESCE(p.latest_premium, p.premium)), 0) AS lob_premium,
                COALESCE(SUM(COALESCE(cc_agg.user_commission, 0)), 0) AS lob_commission
         FROM policy p
         JOIN policy_type pt ON p.line_of_business_id = pt.id
         LEFT JOIN (
             SELECT policy_id, SUM(user_amount) AS user_commission
             FROM commission_calculation
             GROUP BY policy_id
         ) cc_agg ON cc_agg.policy_id = p.id
         WHERE p.is_active = TRUE
           AND p.issued_at IS NOT NULL
           AND p.start_date <= $1
           AND p.writing_user_id = $2
           AND p.insurance_company_id IS NOT NULL
           AND (p.expiry_date >= $3 OR p.expiry_date IS NULL)
           {active_filter_sql}
         GROUP BY p.insurance_company_id, pt.name
         ORDER BY p.insurance_company_id, pt.name"
    );

    let lob_rows = sqlx::query_as::<_, BobLobRow>(&lob_sql)
        .bind(today)
        .bind(writing_user_id)
        .bind(twelve_months_ago)
        .bind(today)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    // Build a map of company_id -> lob list to merge in
    let mut lob_map: HashMap<i32, Vec<Value>> = HashMap::new();
    for row in &lob_rows {
        if let Some(cid) = row.company_id {
            lob_map.entry(cid).or_default().push(json!({
                "name": row.lob_name,
                "policy_count": row.lob_count.unwrap_or(0),
                "total_premium": row.lob_premium.unwrap_or(Decimal::ZERO),
                "total_commission": row.lob_commission.unwrap_or(Decimal::ZERO),
            }));
        }
    }

    // Merge LOBs into companies
    for (cid, lobs) in &lob_map {
        if let Some(company) = companies.get_mut(&Some(*cid)) {
            company["lines_of_business"] = json!(lobs);
        }
    }

    // Unassigned policies
    if include_unassigned {
        let unassigned_sql = format!(
            "SELECT COUNT(p.id) AS policy_count,
                    COALESCE(SUM(COALESCE(p.latest_premium, p.premium)), 0) AS total_premium,
                    COALESCE(SUM(COALESCE(cc_agg.user_commission, 0)), 0) AS total_commission
             FROM policy p
             LEFT JOIN (
                 SELECT policy_id, SUM(user_amount) AS user_commission
                 FROM commission_calculation
                 GROUP BY policy_id
             ) cc_agg ON cc_agg.policy_id = p.id
             WHERE p.is_active = TRUE
               AND p.issued_at IS NOT NULL
               AND p.start_date <= $1
               AND p.writing_user_id = $2
               AND p.insurance_company_id IS NULL
               AND (p.expiry_date >= $3 OR p.expiry_date IS NULL)
               {active_filter_sql}"
        );

        let unassigned = sqlx::query_as::<_, UnassignedRow>(&unassigned_sql)
            .bind(today)
            .bind(writing_user_id)
            .bind(twelve_months_ago)
            .bind(today)
            .fetch_optional(&state.db)
            .await
            .map_err(AppError::Database)?;

        if let Some(u) = unassigned {
            if u.policy_count.unwrap_or(0) > 0 {
                companies.insert(
                    None,
                    json!({
                        "id": null,
                        "name": "Unassigned",
                        "policy_count": u.policy_count.unwrap_or(0),
                        "total_premium": u.total_premium.unwrap_or(Decimal::ZERO),
                        "total_commission": u.total_commission.unwrap_or(Decimal::ZERO),
                        "lines_of_business": []
                    }),
                );
            }
        }
    }

    // Personal vs commercial segment
    let segment_sql = format!(
        "SELECT lob.business_segment,
                COUNT(p.id) AS policy_count,
                COALESCE(SUM(COALESCE(p.latest_premium, p.premium)), 0) AS total_premium,
                COALESCE(SUM(COALESCE(cc_agg.user_commission, 0)), 0) AS total_commission
         FROM policy p
         JOIN line_of_business lob ON p.line_of_business_id = lob.id
         LEFT JOIN (
             SELECT policy_id, SUM(user_amount) AS user_commission
             FROM commission_calculation
             GROUP BY policy_id
         ) cc_agg ON cc_agg.policy_id = p.id
         WHERE p.is_active = TRUE
           AND p.issued_at IS NOT NULL
           AND p.start_date <= $1
           AND p.writing_user_id = $2
           AND (p.expiry_date >= $3 OR p.expiry_date IS NULL)
           {active_filter_sql}
         GROUP BY lob.business_segment"
    );

    let segment_rows = sqlx::query_as::<_, BobSegmentRow>(&segment_sql)
        .bind(today)
        .bind(writing_user_id)
        .bind(twelve_months_ago)
        .bind(today)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let mut personal_stats = json!({"count": 0, "premium": Decimal::ZERO, "commission": Decimal::ZERO});
    let mut commercial_stats = json!({"count": 0, "premium": Decimal::ZERO, "commission": Decimal::ZERO});
    for row in &segment_rows {
        let stats = json!({
            "count": row.policy_count.unwrap_or(0),
            "premium": row.total_premium.unwrap_or(Decimal::ZERO),
            "commission": row.total_commission.unwrap_or(Decimal::ZERO),
        });
        match row.business_segment.as_deref() {
            Some("personal") => personal_stats = stats,
            Some("commercial") => commercial_stats = stats,
            _ => {}
        }
    }

    let mut companies_vec: Vec<Value> = companies.into_values().collect();
    companies_vec.sort_by(|a, b| {
        let pa = a["total_premium"].as_f64().unwrap_or(0.0);
        let pb = b["total_premium"].as_f64().unwrap_or(0.0);
        pb.partial_cmp(&pa).unwrap_or(std::cmp::Ordering::Equal)
    });

    let total_policies: i64 = companies_vec
        .iter()
        .map(|c| c["policy_count"].as_i64().unwrap_or(0))
        .sum();
    let total_premium: f64 = companies_vec
        .iter()
        .map(|c| c["total_premium"].as_f64().unwrap_or(0.0))
        .sum();
    let total_commission: f64 = companies_vec
        .iter()
        .map(|c| c["total_commission"].as_f64().unwrap_or(0.0))
        .sum();

    let agent_name = if current_user.username.is_empty() {
        current_user.email.clone()
    } else {
        current_user.username.clone()
    };

    Ok(Json(json!({
        "date_range": {
            "from": twelve_months_ago,
            "to": today,
        },
        "agent": {
            "id": writing_user_id,
            "name": agent_name,
        },
        "summary": {
            "total_policies": total_policies,
            "total_premium": total_premium,
            "total_commission": total_commission,
            "company_count": companies_vec.iter().filter(|c| c["id"] != Value::Null).count(),
            "personal": personal_stats,
            "commercial": commercial_stats,
        },
        "companies": companies_vec,
    })))
}

// ─── /api/analytics/earnings ──────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct EarningsEventRow {
    statement_month: Option<String>,
    transaction_type: Option<String>,
    is_renewal: Option<bool>,
    premium: Option<Decimal>,
    commission_rate: Option<Decimal>,
    actual_commission: Option<Decimal>,
    event_lob_name: Option<String>,
    policy_lob_name: Option<String>,
    company_name: Option<String>,
}

pub async fn get_earnings(
    State(state): State<AppState>,
    Query(params): Query<EarningsParams>,
) -> ApiResult<Json<Value>> {
    let today = Local::now();
    let default_fiscal_year = if today.month() == 12 {
        today.year() + 1
    } else {
        today.year()
    };
    let fiscal_year = params.fiscal_year.unwrap_or(default_fiscal_year);
    let fiscal_start_year = fiscal_year - 1;

    // Build statement months for fiscal year: Dec(Y-1) through Nov(Y)
    let mut statement_months: Vec<String> = Vec::new();
    statement_months.push(format!("{fiscal_start_year}-12"));
    for m in 1..12_u32 {
        statement_months.push(format!("{fiscal_year}-{m:02}"));
    }

    // Build LIKE conditions as a SQL array match
    // Use ANY with LIKE — or generate OR conditions with positional params
    // Simplest: cast to text and use = ANY($1::text[])
    // But statement_month can be YYYY-MM-DD so we need LIKE matching.
    // Use regexp_like-style: statement_month ~ ('^' || months_joined || ')')
    // OR: pass as unnest and use LIKE. For simplicity, build an OR chain.
    let month_conditions: Vec<String> = statement_months
        .iter()
        .enumerate()
        .map(|(i, _)| format!("pe.statement_month LIKE ${} || '%'", i + 1))
        .collect();
    let month_or = if month_conditions.is_empty() {
        "FALSE".to_string()
    } else {
        format!("({})", month_conditions.join(" OR "))
    };

    let sql = format!(
        "SELECT pe.statement_month,
                pe.transaction_type,
                p.is_renewal,
                pe.premium,
                pe.commission_rate,
                pe.actual_commission,
                pt_event.name AS event_lob_name,
                pt_policy.name AS policy_lob_name,
                ic.name AS company_name
         FROM policy_event pe
         JOIN policy p ON pe.policy_id = p.id
         LEFT JOIN policy_type pt_event ON pe.line_of_business_id = pt_event.id
         LEFT JOIN policy_type pt_policy ON p.line_of_business_id = pt_policy.id
         LEFT JOIN insurance_company ic ON p.insurance_company_id = ic.id
         WHERE pe.deleted_at IS NULL
           AND p.issued_at IS NOT NULL
           AND pe.transaction_type NOT IN ('NRW', 'LAP')
           AND {month_or}"
    );

    let mut q = sqlx::query_as::<_, EarningsEventRow>(&sql);
    for m in &statement_months {
        q = q.bind(m);
    }
    let events = q.fetch_all(&state.db).await.map_err(AppError::Database)?;

    // Process into monthly buckets
    let mut monthly_data: HashMap<String, (Decimal, Decimal, i64)> = HashMap::new(); // month -> (nb, rwl, count)
    let mut new_business_total = Decimal::ZERO;
    let mut renewal_total = Decimal::ZERO;
    let mut lob_breakdown: HashMap<String, (Decimal, Decimal, i64)> = HashMap::new();
    let mut company_breakdown: HashMap<String, (Decimal, Decimal, i64)> = HashMap::new();

    for event in &events {
        let commission = event.actual_commission.unwrap_or(Decimal::ZERO);
        if commission == Decimal::ZERO {
            continue;
        }

        let stmt_month = match &event.statement_month {
            Some(s) => s.clone(),
            None => continue,
        };
        if stmt_month.len() < 7 {
            continue;
        }
        let (year_str, month_str) = stmt_month.split_at(4);
        let year: i32 = year_str.parse().unwrap_or(0);
        let month: u32 = month_str.trim_start_matches('-').get(..2).and_then(|s| s.parse().ok()).unwrap_or(0);
        if year == 0 || month == 0 {
            continue;
        }
        let payment_month = if month == 12 {
            format!("{}-01", year + 1)
        } else {
            format!("{}-{:02}", year, month + 1)
        };

        let mut is_renewal = event.is_renewal.unwrap_or(false);
        match event.transaction_type.as_deref() {
            Some("RWL") | Some("RENEWAL") => is_renewal = true,
            Some("NBS") | Some("NEW BUSINESS") => is_renewal = false,
            _ => {}
        }

        let entry = monthly_data.entry(payment_month.clone()).or_insert((Decimal::ZERO, Decimal::ZERO, 0));
        entry.2 += 1;
        if is_renewal {
            entry.1 += commission;
            renewal_total += commission;
        } else {
            entry.0 += commission;
            new_business_total += commission;
        }

        let lob_name = event
            .event_lob_name
            .as_deref()
            .or(event.policy_lob_name.as_deref())
            .unwrap_or("Unassigned")
            .to_string();
        let le = lob_breakdown.entry(lob_name).or_insert((Decimal::ZERO, Decimal::ZERO, 0));
        le.2 += 1;
        if is_renewal { le.1 += commission; } else { le.0 += commission; }

        let company_name = event.company_name.as_deref().unwrap_or("Unassigned").to_string();
        let ce = company_breakdown.entry(company_name).or_insert((Decimal::ZERO, Decimal::ZERO, 0));
        ce.2 += 1;
        if is_renewal { ce.1 += commission; } else { ce.0 += commission; }
    }

    let mut monthly_list: Vec<Value> = monthly_data
        .iter()
        .map(|(month, (nb, rwl, count))| {
            json!({
                "month": month,
                "new_business": nb,
                "renewal": rwl,
                "total": nb + rwl,
                "policy_count": count,
            })
        })
        .collect();
    monthly_list.sort_by(|a, b| {
        a["month"].as_str().unwrap_or("").cmp(b["month"].as_str().unwrap_or(""))
    });

    let mut lob_list: Vec<Value> = lob_breakdown
        .iter()
        .map(|(name, (nb, rwl, count))| {
            json!({
                "name": name,
                "new_business": nb,
                "renewal": rwl,
                "total": nb + rwl,
                "count": count,
            })
        })
        .collect();
    lob_list.sort_by(|a, b| {
        b["total"].as_f64().unwrap_or(0.0).partial_cmp(&a["total"].as_f64().unwrap_or(0.0))
            .unwrap_or(std::cmp::Ordering::Equal)
    });

    let mut company_list: Vec<Value> = company_breakdown
        .iter()
        .map(|(name, (nb, rwl, count))| {
            json!({
                "name": name,
                "new_business": nb,
                "renewal": rwl,
                "total": nb + rwl,
                "count": count,
            })
        })
        .collect();
    company_list.sort_by(|a, b| {
        b["total"].as_f64().unwrap_or(0.0).partial_cmp(&a["total"].as_f64().unwrap_or(0.0))
            .unwrap_or(std::cmp::Ordering::Equal)
    });

    let period = format!("December {fiscal_start_year} - November {fiscal_year} (Paid in {fiscal_year})");
    Ok(Json(json!({
        "fiscal_year": fiscal_year,
        "period": period,
        "summary": {
            "new_business": new_business_total,
            "renewal": renewal_total,
            "total": new_business_total + renewal_total,
            "policy_count": events.len(),
        },
        "monthly": monthly_list,
        "by_line_of_business": lob_list,
        "by_company": company_list,
    })))
}

// ─── /api/analytics/earnings/month-details ────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct MonthDetailRow {
    id: i32,
    policy_number: Option<String>,
    client_customer_code: Option<String>,
    client_name: Option<String>,
    company_name: Option<String>,
    event_lob_name: Option<String>,
    policy_lob_name: Option<String>,
    transaction_type: Option<String>,
    is_renewal: Option<bool>,
    premium: Option<Decimal>,
    commission_rate: Option<Decimal>,
    actual_commission: Option<Decimal>,
}

pub async fn get_month_earnings_details(
    State(state): State<AppState>,
    Query(params): Query<MonthDetailsParams>,
) -> ApiResult<Json<Value>> {
    let month = params
        .month
        .ok_or_else(|| AppError::BadRequest("month parameter is required (YYYY-MM)".into()))?;

    let parts: Vec<&str> = month.splitn(2, '-').collect();
    if parts.len() != 2 {
        return Err(AppError::BadRequest("Invalid month format. Use YYYY-MM".into()));
    }
    let year: i32 = parts[0]
        .parse()
        .map_err(|_| AppError::BadRequest("Invalid month format".into()))?;
    let payment_month_num: u32 = parts[1]
        .parse()
        .map_err(|_| AppError::BadRequest("Invalid month format".into()))?;

    let (stmt_year, stmt_month) = if payment_month_num == 1 {
        (year - 1, 12u32)
    } else {
        (year, payment_month_num - 1)
    };
    let statement_month_str = format!("{stmt_year}-{stmt_month:02}");

    let rows = sqlx::query_as::<_, MonthDetailRow>(
        "SELECT pe.id,
                pe.policy_number,
                pe.client_customer_code,
                c.name AS client_name,
                ic.name AS company_name,
                pt_event.name AS event_lob_name,
                pt_policy.name AS policy_lob_name,
                pe.transaction_type,
                p.is_renewal,
                pe.premium,
                pe.commission_rate,
                pe.actual_commission
         FROM policy_event pe
         JOIN policy p ON pe.policy_id = p.id
         LEFT JOIN client c ON p.client_customer_code = c.customer_code
         LEFT JOIN policy_type pt_event ON pe.line_of_business_id = pt_event.id
         LEFT JOIN policy_type pt_policy ON p.line_of_business_id = pt_policy.id
         LEFT JOIN insurance_company ic ON p.insurance_company_id = ic.id
         WHERE pe.deleted_at IS NULL
           AND p.issued_at IS NOT NULL
           AND pe.transaction_type NOT IN ('NRW', 'LAP')
           AND pe.statement_month LIKE $1 || '%'
         ORDER BY pe.policy_number",
    )
    .bind(&statement_month_str)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let transactions: Vec<Value> = rows
        .iter()
        .map(|e| {
            let mut is_renewal = e.is_renewal.unwrap_or(false);
            match e.transaction_type.as_deref() {
                Some("RWL") | Some("RENEWAL") => is_renewal = true,
                Some("NBS") | Some("NEW BUSINESS") => is_renewal = false,
                _ => {}
            }
            json!({
                "id": e.id,
                "policy_number": e.policy_number,
                "client_customer_code": e.client_customer_code,
                "client_name": e.client_name,
                "company_name": e.company_name,
                "lob_name": e.event_lob_name.as_ref().or(e.policy_lob_name.as_ref()),
                "transaction_type": e.transaction_type,
                "is_renewal": is_renewal,
                "premium": e.premium.unwrap_or(Decimal::ZERO),
                "commission_rate": e.commission_rate,
                "commission": e.actual_commission.unwrap_or(Decimal::ZERO),
            })
        })
        .collect();

    Ok(Json(json!({
        "month": month,
        "statement_month": statement_month_str,
        "transactions": transactions,
    })))
}

// ─── /api/analytics/retention-rate ───────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct ExpiringPolicyRow {
    policy_number: Option<String>,
    is_active: Option<bool>,
    expiry_date: Option<NaiveDate>,
}

pub async fn get_retention_rate(
    State(state): State<AppState>,
) -> ApiResult<Json<Value>> {
    let today = Local::now().date_naive();
    let twelve_months_ago = today
        .checked_sub_months(chrono::Months::new(12))
        .unwrap_or(today);

    let expiring = sqlx::query_as::<_, ExpiringPolicyRow>(
        "SELECT policy_number, is_active, expiry_date
         FROM policy
         WHERE expiry_date >= $1 AND expiry_date <= $2",
    )
    .bind(twelve_months_ago)
    .bind(today)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut renewed_count = 0i64;
    let mut not_renewed_count = 0i64;

    for policy in &expiring {
        if policy.is_active.unwrap_or(false) {
            renewed_count += 1;
        } else {
            // Check for a renewal record
            let has_renewal: bool = sqlx::query_scalar(
                "SELECT EXISTS(
                     SELECT 1 FROM policy
                     WHERE policy_number = $1
                       AND is_renewal = TRUE
                       AND start_date >= $2
                 )",
            )
            .bind(&policy.policy_number)
            .bind(policy.expiry_date)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

            if has_renewal {
                renewed_count += 1;
            } else {
                not_renewed_count += 1;
            }
        }
    }

    let total = renewed_count + not_renewed_count;
    let rate = if total > 0 {
        (renewed_count as f64 / total as f64 * 100.0 * 10.0).round() / 10.0
    } else {
        0.0
    };

    Ok(Json(json!({
        "rate": rate,
        "renewed": renewed_count,
        "not_renewed": not_renewed_count,
        "total": total,
        "period": "12 months",
    })))
}

// ─── /api/analytics/policy-growth ────────────────────────────────────────────

pub async fn get_policy_growth(
    State(state): State<AppState>,
) -> ApiResult<Json<Value>> {
    let today = Local::now().date_naive();
    let first_of_month = today.with_day(1).unwrap_or(today);
    let current_month_str = first_of_month.format("%Y-%m").to_string();

    let nbs_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM policy_event
         WHERE statement_month = $1
           AND transaction_type = 'NBS'
           AND deleted_at IS NULL",
    )
    .bind(&current_month_str)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let xlc_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM policy_event
         WHERE statement_month = $1
           AND transaction_type = 'XLC'
           AND deleted_at IS NULL",
    )
    .bind(&current_month_str)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let expired_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM policy
         WHERE expiry_date >= $1
           AND expiry_date <= $2
           AND is_active = FALSE",
    )
    .bind(first_of_month)
    .bind(today)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_active: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM policy WHERE is_active = TRUE",
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_cancelled = xlc_count + expired_count;
    let net_growth = nbs_count - total_cancelled;

    Ok(Json(json!({
        "net": net_growth,
        "added": nbs_count,
        "cancelled": total_cancelled,
        "active": total_active,
        "month": current_month_str,
    })))
}

// ─── /api/analytics/avg-policy-value ─────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct AvgPolicyRow {
    count: Option<i64>,
    avg_premium: Option<Decimal>,
    avg_commission: Option<Decimal>,
}

pub async fn get_avg_policy_value(
    State(state): State<AppState>,
) -> ApiResult<Json<Value>> {
    let row = sqlx::query_as::<_, AvgPolicyRow>(
        "SELECT COUNT(id) AS count,
                AVG(COALESCE(latest_premium, premium)) AS avg_premium,
                AVG(COALESCE(latest_premium, premium) * COALESCE(commission_rate, 0)) AS avg_commission
         FROM policy
         WHERE is_active = TRUE",
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "avg_premium": row.avg_premium.unwrap_or(Decimal::ZERO),
        "avg_commission": row.avg_commission.unwrap_or(Decimal::ZERO),
        "count": row.count.unwrap_or(0),
    })))
}

// ─── /api/analytics/client-acquisition ───────────────────────────────────────

pub async fn get_client_acquisition(
    State(state): State<AppState>,
) -> ApiResult<Json<Value>> {
    let today = Local::now().date_naive();
    let first_of_month = today.with_day(1).unwrap_or(today);

    let new_this_month: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM (
             SELECT client_customer_code, MIN(start_date) AS first_policy_date
             FROM policy
             GROUP BY client_customer_code
         ) sub
         WHERE first_policy_date >= $1 AND first_policy_date <= $2",
    )
    .bind(first_of_month)
    .bind(today)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total_active: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM client WHERE active = TRUE",
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "this_month": new_this_month,
        "total": total_active,
        "month": first_of_month.format("%Y-%m").to_string(),
    })))
}

// ─── /api/analytics/customer-type-breakdown ──────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct SegmentRow {
    business_segment: Option<String>,
    count: Option<i64>,
    total_premium: Option<Decimal>,
    total_commission: Option<Decimal>,
}

pub async fn get_customer_type_breakdown(
    State(state): State<AppState>,
) -> ApiResult<Json<Value>> {
    let rows = sqlx::query_as::<_, SegmentRow>(
        "SELECT lob.business_segment,
                COUNT(p.id) AS count,
                COALESCE(SUM(COALESCE(p.latest_premium, p.premium)), 0) AS total_premium,
                COALESCE(SUM(
                    COALESCE(p.latest_premium, p.premium) * COALESCE(p.commission_rate, 0)
                ), 0) AS total_commission
         FROM policy p
         JOIN line_of_business lob ON p.line_of_business_id = lob.id
         WHERE p.is_active = TRUE
         GROUP BY lob.business_segment",
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut personal = json!({"count": 0, "premium": Decimal::ZERO, "commission": Decimal::ZERO});
    let mut commercial = json!({"count": 0, "premium": Decimal::ZERO, "commission": Decimal::ZERO});
    let mut total_count = 0i64;
    let mut total_premium = Decimal::ZERO;
    let mut total_commission = Decimal::ZERO;

    for row in &rows {
        let count = row.count.unwrap_or(0);
        let premium = row.total_premium.unwrap_or(Decimal::ZERO);
        let commission = row.total_commission.unwrap_or(Decimal::ZERO);
        total_count += count;
        total_premium += premium;
        total_commission += commission;
        let stats = json!({
            "count": count,
            "premium": premium,
            "commission": commission,
        });
        match row.business_segment.as_deref() {
            Some("personal") => personal = stats,
            Some("commercial") => commercial = stats,
            _ => {}
        }
    }

    Ok(Json(json!({
        "personal": personal,
        "commercial": commercial,
        "total": {
            "count": total_count,
            "premium": total_premium,
            "commission": total_commission,
        },
    })))
}

// ─── /api/analytics/top-insurance-companies ──────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct TopCompanyRow {
    company_id: Option<i32>,
    company_name: Option<String>,
    policy_count: Option<i64>,
    total_premium: Option<Decimal>,
    total_commission: Option<Decimal>,
}

pub async fn get_top_insurance_companies(
    State(state): State<AppState>,
    Query(params): Query<TopCompaniesParams>,
) -> ApiResult<Json<Value>> {
    let limit = params.limit.unwrap_or(5).min(50);

    let rows = sqlx::query_as::<_, TopCompanyRow>(
        "SELECT ic.id AS company_id, ic.name AS company_name,
                COUNT(p.id) AS policy_count,
                COALESCE(SUM(COALESCE(p.latest_premium, p.premium)), 0) AS total_premium,
                COALESCE(SUM(
                    COALESCE(p.latest_premium, p.premium) * COALESCE(p.commission_rate, 0)
                ), 0) AS total_commission
         FROM insurance_company ic
         JOIN policy p ON ic.id = p.insurance_company_id
         WHERE p.is_active = TRUE
         GROUP BY ic.id, ic.name
         ORDER BY total_premium DESC
         LIMIT $1",
    )
    .bind(limit)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let companies: Vec<Value> = rows
        .iter()
        .map(|r| {
            json!({
                "id": r.company_id,
                "name": r.company_name,
                "policy_count": r.policy_count.unwrap_or(0),
                "total_premium": r.total_premium.unwrap_or(Decimal::ZERO),
                "total_commission": r.total_commission.unwrap_or(Decimal::ZERO),
            })
        })
        .collect();

    Ok(Json(json!({ "companies": companies })))
}
