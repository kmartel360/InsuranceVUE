use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{delete, get, post, put},
};
use chrono::NaiveDateTime;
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
        .route("/api/budgets", get(list_budgets).post(create_budget))
        // static routes before /{id}
        .route("/api/budgets/copy-year", post(copy_year))
        .route(
            "/api/budgets/projection/{year}",
            get(get_projection),
        )
        .route(
            "/api/budgets/{id}",
            get(get_budget).put(update_budget).delete(delete_budget),
        )
        .route(
            "/api/budgets/{id}/monthly/{month}",
            put(update_month),
        )
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct BudgetRow {
    id: i32,
    user_id: i32,
    category: String,
    tax_category_id: Option<i32>,
    year: i32,
    is_deductible: bool,
    description: Option<String>,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
    // joined
    tax_label: Option<String>,
    tax_value: Option<String>,
}

#[derive(Debug, sqlx::FromRow)]
struct BudgetMonthRow {
    id: i32,
    budget_id: i32,
    month: i32,
    amount: Decimal,
    notes: Option<String>,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
}

// Build a full JSON budget object with monthly_amounts array
fn build_budget_json(budget: &BudgetRow, months: &[BudgetMonthRow]) -> Value {
    let mut monthly_amounts: Vec<Value> = Vec::with_capacity(12);
    for m in 1..=12i32 {
        let month_row = months.iter().find(|r| r.month == m);
        monthly_amounts.push(json!({
            "month": m,
            "amount": month_row.map(|r| r.amount).unwrap_or(Decimal::ZERO),
            "notes": month_row.and_then(|r| r.notes.as_deref()),
        }));
    }

    let annual_total: Decimal = months.iter().map(|r| r.amount).sum();

    json!({
        "id": budget.id,
        "user_id": budget.user_id,
        "category": budget.category,
        "tax_category_id": budget.tax_category_id,
        "year": budget.year,
        "is_deductible": budget.is_deductible,
        "description": budget.description,
        "created_at": budget.created_at,
        "updated_at": budget.updated_at,
        "tax_category": {
            "id": budget.tax_category_id,
            "label": budget.tax_label,
            "value": budget.tax_value,
        },
        "monthly_amounts": monthly_amounts,
        "annual_total": annual_total,
    })
}

// ═══════════════════════════════════════════════════════════════════════════════
// BUDGET ENDPOINTS
// ═══════════════════════════════════════════════════════════════════════════════

#[derive(Debug, Deserialize)]
pub struct BudgetListParams {
    pub year: Option<i32>,
    pub category: Option<String>,
}

pub async fn list_budgets(
    State(state): State<AppState>,
    user: CurrentUser,
    Query(params): Query<BudgetListParams>,
) -> ApiResult<Json<Value>> {
    let budgets = sqlx::query_as::<_, BudgetRow>(
        "SELECT b.id, b.user_id, b.category, b.tax_category_id, b.year,
                b.is_deductible, b.description, b.created_at, b.updated_at,
                tc.label AS tax_label, tc.value AS tax_value
         FROM budget b
         LEFT JOIN tax_category tc ON tc.id = b.tax_category_id
         WHERE b.user_id = $1
           AND ($2::int IS NULL OR b.year = $2)
           AND ($3::text IS NULL OR b.category ILIKE $3)
         ORDER BY b.year DESC, b.category",
    )
    .bind(user.id)
    .bind(params.year)
    .bind(params.category.as_deref())
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut data: Vec<Value> = Vec::with_capacity(budgets.len());
    for budget in &budgets {
        let months = fetch_months(&state.db, budget.id).await?;
        data.push(build_budget_json(budget, &months));
    }

    Ok(Json(json!({ "success": true, "budgets": data, "count": data.len() })))
}

pub async fn create_budget(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let category = body["category"]
        .as_str()
        .ok_or(AppError::BadRequest("category is required".to_owned()))?
        .to_owned();
    let year = body["year"]
        .as_i64()
        .ok_or(AppError::BadRequest("year is required".to_owned()))? as i32;
    let initial_amount: Decimal = body["initial_amount"]
        .as_f64()
        .and_then(|v| Decimal::try_from(v).ok())
        .unwrap_or(Decimal::ZERO);

    let id: i32 = sqlx::query_scalar!(
        "INSERT INTO budget
            (user_id, category, tax_category_id, year, is_deductible, description)
         VALUES ($1,$2,$3,$4,$5,$6)
         RETURNING id",
        user.id,
        category,
        body["tax_category_id"].as_i64().map(|v| v as i32),
        year,
        body["is_deductible"].as_bool().unwrap_or(false),
        body["description"].as_str(),
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    // Create 12 BudgetMonth rows
    for month in 1i32..=12 {
        sqlx::query!(
            "INSERT INTO budget_month (budget_id, month, amount) VALUES ($1,$2,$3)
             ON CONFLICT (budget_id, month) DO NOTHING",
            id,
            month,
            initial_amount,
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;
    }

    let budget = fetch_budget_row(&state.db, id, user.id).await?.ok_or(AppError::NotFound)?;
    let months = fetch_months(&state.db, id).await?;

    Ok(Json(json!({
        "success": true,
        "budget": build_budget_json(&budget, &months),
        "message": "Budget created successfully",
    })))
}

pub async fn get_budget(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let budget = fetch_budget_row(&state.db, id, user.id)
        .await?
        .ok_or(AppError::NotFound)?;
    let months = fetch_months(&state.db, id).await?;

    Ok(Json(json!({
        "success": true,
        "budget": build_budget_json(&budget, &months),
    })))
}

pub async fn update_budget(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let updated = sqlx::query!(
        "UPDATE budget SET
            category        = COALESCE($1, category),
            tax_category_id = COALESCE($2, tax_category_id),
            is_deductible   = COALESCE($3, is_deductible),
            description     = COALESCE($4, description),
            updated_at      = NOW()
         WHERE id = $5 AND user_id = $6",
        body["category"].as_str(),
        body["tax_category_id"].as_i64().map(|v| v as i32),
        body["is_deductible"].as_bool(),
        body["description"].as_str(),
        id,
        user.id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if updated.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    let budget = fetch_budget_row(&state.db, id, user.id).await?.ok_or(AppError::NotFound)?;
    let months = fetch_months(&state.db, id).await?;

    Ok(Json(json!({
        "success": true,
        "budget": build_budget_json(&budget, &months),
        "message": "Budget updated",
    })))
}

pub async fn delete_budget(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let deleted = sqlx::query!(
        "DELETE FROM budget WHERE id = $1 AND user_id = $2",
        id,
        user.id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({ "success": true, "message": "Budget deleted" })))
}

#[derive(Debug, Deserialize)]
pub struct UpdateMonthParams {
    pub rollover: Option<String>,
}

pub async fn update_month(
    State(state): State<AppState>,
    user: CurrentUser,
    Path((id, month)): Path<(i32, i32)>,
    Query(params): Query<UpdateMonthParams>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    if month < 1 || month > 12 {
        return Err(AppError::BadRequest(
            "month must be between 1 and 12".to_owned(),
        ));
    }

    let amount: Decimal = body["amount"]
        .as_f64()
        .and_then(|v| Decimal::try_from(v).ok())
        .ok_or(AppError::BadRequest("amount is required".to_owned()))?;

    // Verify budget belongs to user
    let budget_exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM budget WHERE id = $1 AND user_id = $2)",
    )
    .bind(id)
    .bind(user.id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    if !budget_exists {
        return Err(AppError::NotFound);
    }

    let rollover = params.rollover.as_deref() == Some("true");

    if rollover {
        // Update this month AND all subsequent months
        sqlx::query!(
            "UPDATE budget_month SET
                amount     = $1,
                notes      = COALESCE($2, notes),
                updated_at = NOW()
             WHERE budget_id = $3 AND month >= $4",
            amount,
            body["notes"].as_str(),
            id,
            month,
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;
    } else {
        sqlx::query!(
            "INSERT INTO budget_month (budget_id, month, amount, notes)
             VALUES ($1,$2,$3,$4)
             ON CONFLICT (budget_id, month) DO UPDATE SET
                amount     = EXCLUDED.amount,
                notes      = COALESCE(EXCLUDED.notes, budget_month.notes),
                updated_at = NOW()",
            id,
            month,
            amount,
            body["notes"].as_str(),
        )
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;
    }

    let budget = fetch_budget_row(&state.db, id, user.id).await?.ok_or(AppError::NotFound)?;
    let months = fetch_months(&state.db, id).await?;

    Ok(Json(json!({
        "success": true,
        "budget": build_budget_json(&budget, &months),
        "message": if rollover {
            format!("Months {month}–12 updated (rollover)")
        } else {
            format!("Month {month} updated")
        },
    })))
}

pub async fn copy_year(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let from_year = body["from_year"]
        .as_i64()
        .ok_or(AppError::BadRequest("from_year is required".to_owned()))? as i32;
    let to_year = body["to_year"]
        .as_i64()
        .ok_or(AppError::BadRequest("to_year is required".to_owned()))? as i32;

    if from_year == to_year {
        return Err(AppError::BadRequest(
            "from_year and to_year must be different".to_owned(),
        ));
    }

    // Fail if to_year already has budgets for this user
    let to_exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM budget WHERE user_id = $1 AND year = $2)",
    )
    .bind(user.id)
    .bind(to_year)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    if to_exists {
        return Err(AppError::Conflict(format!(
            "Budgets for year {to_year} already exist. Delete them first."
        )));
    }

    // Fetch source budgets
    let source_budgets = sqlx::query_as::<_, BudgetRow>(
        "SELECT b.id, b.user_id, b.category, b.tax_category_id, b.year,
                b.is_deductible, b.description, b.created_at, b.updated_at,
                tc.label AS tax_label, tc.value AS tax_value
         FROM budget b
         LEFT JOIN tax_category tc ON tc.id = b.tax_category_id
         WHERE b.user_id = $1 AND b.year = $2
         ORDER BY b.id",
    )
    .bind(user.id)
    .bind(from_year)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    if source_budgets.is_empty() {
        return Err(AppError::BadRequest(format!(
            "No budgets found for year {from_year}"
        )));
    }

    let mut copied = 0i32;

    for src in &source_budgets {
        let new_id: i32 = sqlx::query_scalar!(
            "INSERT INTO budget
                (user_id, category, tax_category_id, year, is_deductible, description)
             VALUES ($1,$2,$3,$4,$5,$6)
             RETURNING id",
            src.user_id,
            src.category,
            src.tax_category_id,
            to_year,
            src.is_deductible,
            src.description,
        )
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

        let src_months = fetch_months(&state.db, src.id).await?;
        for mrow in &src_months {
            sqlx::query!(
                "INSERT INTO budget_month (budget_id, month, amount, notes)
                 VALUES ($1,$2,$3,$4)
                 ON CONFLICT (budget_id, month) DO NOTHING",
                new_id,
                mrow.month,
                mrow.amount,
                mrow.notes.as_deref(),
            )
            .execute(&state.db)
            .await
            .map_err(AppError::Database)?;
        }

        // Ensure all 12 months exist (fill gaps with 0)
        for m in 1i32..=12 {
            sqlx::query!(
                "INSERT INTO budget_month (budget_id, month, amount)
                 VALUES ($1,$2,0)
                 ON CONFLICT (budget_id, month) DO NOTHING",
                new_id,
                m,
            )
            .execute(&state.db)
            .await
            .map_err(AppError::Database)?;
        }

        copied += 1;
    }

    Ok(Json(json!({
        "success": true,
        "copied": copied,
        "from_year": from_year,
        "to_year": to_year,
        "message": format!("{copied} budgets copied from {from_year} to {to_year}"),
    })))
}

pub async fn get_projection(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(year): Path<i32>,
) -> ApiResult<Json<Value>> {
    let budgets = sqlx::query_as::<_, BudgetRow>(
        "SELECT b.id, b.user_id, b.category, b.tax_category_id, b.year,
                b.is_deductible, b.description, b.created_at, b.updated_at,
                tc.label AS tax_label, tc.value AS tax_value
         FROM budget b
         LEFT JOIN tax_category tc ON tc.id = b.tax_category_id
         WHERE b.user_id = $1 AND b.year = $2
         ORDER BY b.category",
    )
    .bind(user.id)
    .bind(year)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let (data, is_projection): (Vec<Value>, bool) = if !budgets.is_empty() {
        let mut v = Vec::new();
        for b in &budgets {
            let months = fetch_months(&state.db, b.id).await?;
            v.push(build_budget_json(b, &months));
        }
        (v, false)
    } else {
        // Fall back to previous year as projection
        let prev_year = year - 1;
        let prev_budgets = sqlx::query_as::<_, BudgetRow>(
            "SELECT b.id, b.user_id, b.category, b.tax_category_id, b.year,
                    b.is_deductible, b.description, b.created_at, b.updated_at,
                    tc.label AS tax_label, tc.value AS tax_value
             FROM budget b
             LEFT JOIN tax_category tc ON tc.id = b.tax_category_id
             WHERE b.user_id = $1 AND b.year = $2
             ORDER BY b.category",
        )
        .bind(user.id)
        .bind(prev_year)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

        let mut v = Vec::new();
        for b in &prev_budgets {
            let months = fetch_months(&state.db, b.id).await?;
            let mut entry = build_budget_json(b, &months);
            entry["is_projection"] = json!(true);
            entry["projection_source_year"] = json!(prev_year);
            v.push(entry);
        }
        (v, true)
    };

    Ok(Json(json!({
        "success": true,
        "year": year,
        "is_projection": is_projection,
        "budgets": data,
        "count": data.len(),
    })))
}

// ─── Private helpers ──────────────────────────────────────────────────────────

async fn fetch_budget_row(
    db: &sqlx::PgPool,
    id: i32,
    user_id: i32,
) -> Result<Option<BudgetRow>, AppError> {
    sqlx::query_as::<_, BudgetRow>(
        "SELECT b.id, b.user_id, b.category, b.tax_category_id, b.year,
                b.is_deductible, b.description, b.created_at, b.updated_at,
                tc.label AS tax_label, tc.value AS tax_value
         FROM budget b
         LEFT JOIN tax_category tc ON tc.id = b.tax_category_id
         WHERE b.id = $1 AND b.user_id = $2",
    )
    .bind(id)
    .bind(user_id)
    .fetch_optional(db)
    .await
    .map_err(AppError::Database)
}

async fn fetch_months(
    db: &sqlx::PgPool,
    budget_id: i32,
) -> Result<Vec<BudgetMonthRow>, AppError> {
    sqlx::query_as::<_, BudgetMonthRow>(
        "SELECT id, budget_id, month, amount, notes, created_at, updated_at
         FROM budget_month WHERE budget_id = $1 ORDER BY month",
    )
    .bind(budget_id)
    .fetch_all(db)
    .await
    .map_err(AppError::Database)
}
