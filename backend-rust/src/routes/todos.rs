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
        .route("/api/todos", get(list_todos).post(create_todo))
        .route(
            "/api/todos/{id}",
            get(get_todo).put(update_todo).delete(delete_todo),
        )
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct TodoRow {
    pub id: i32,
    pub note: String,
    pub description: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
    pub completed: Option<bool>,
    pub completed_at: Option<NaiveDate>,
    pub reminder_sent: Option<bool>,
    pub created_at: Option<NaiveDate>,
    pub updated_at: Option<NaiveDate>,
    pub priority: Option<String>,
    pub category: Option<String>,
    pub client_customer_code: Option<String>,
    pub completed_by: Option<String>,
}

const TODO_SELECT: &str =
    "SELECT id, note, description, follow_up_date, completed, completed_at,
            reminder_sent, created_at, updated_at, priority, category,
            client_customer_code, completed_by
     FROM todo_items";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize, Default)]
pub struct ListTodosParams {
    pub page: Option<i64>,
    pub limit: Option<i64>,
    pub sort: Option<String>,
    pub order: Option<String>,
    #[serde(rename = "filter[client_customer_code_eq]")]
    pub filter_cc_eq: Option<String>,
    #[serde(rename = "filter[completed_eq]")]
    pub filter_completed_eq: Option<String>,
    #[serde(rename = "filter[priority_eq]")]
    pub filter_priority_eq: Option<String>,
    #[serde(rename = "filter[category_eq]")]
    pub filter_category_eq: Option<String>,
}

// ─── GET /api/todos ───────────────────────────────────────────────────────────

pub async fn list_todos(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListTodosParams>,
) -> ApiResult<impl IntoResponse> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.limit.unwrap_or(50).min(500).max(1);
    let offset = (page - 1) * per_page;

    let sort_col = match params.sort.as_deref().unwrap_or("follow_up_date") {
        "created_at"  => "created_at",
        "priority"    => "priority",
        "category"    => "category",
        "completed"   => "completed",
        _             => "follow_up_date",
    };
    let sort_dir = if params.order.as_deref() == Some("desc") { "DESC" } else { "ASC" };

    let mut cnt: QueryBuilder<Postgres> = QueryBuilder::new("SELECT COUNT(*) FROM todo_items");
    push_todo_where(&mut cnt, &params);

    let total: i64 = cnt
        .build_query_scalar()
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let mut qb: QueryBuilder<Postgres> = QueryBuilder::new(TODO_SELECT);
    push_todo_where(&mut qb, &params);
    qb.push(format!(" ORDER BY {} {} NULLS LAST", sort_col, sort_dir));
    qb.push(" LIMIT ").push_bind(per_page);
    qb.push(" OFFSET ").push_bind(offset);

    let rows = qb
        .build_query_as::<TodoRow>()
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
        Ok(Json(json!({ "data": rows, "total": total })))
    }
}

fn push_todo_where(qb: &mut QueryBuilder<Postgres>, params: &ListTodosParams) {
    let mut has_where = false;

    macro_rules! push_cond {
        ($cond:expr) => {
            if !has_where { qb.push(" WHERE "); has_where = true; } else { qb.push(" AND "); }
            $cond
        };
    }

    if let Some(ref v) = params.filter_cc_eq {
        push_cond!(qb.push("client_customer_code = ").push_bind(v.clone()));
    }
    if let Some(ref v) = params.filter_completed_eq {
        let completed = v == "true";
        push_cond!(qb.push("completed = ").push_bind(completed));
    }
    if let Some(ref v) = params.filter_priority_eq {
        push_cond!(qb.push("priority = ").push_bind(v.clone()));
    }
    if let Some(ref v) = params.filter_category_eq {
        push_cond!(qb.push("category = ").push_bind(v.clone()));
    }
}

// ─── GET /api/todos/:id ───────────────────────────────────────────────────────

pub async fn get_todo(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let row = sqlx::query_as::<_, TodoRow>(
        &format!("{} WHERE id = $1", TODO_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/todos ──────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateTodoBody {
    pub note: String,
    pub description: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
    pub completed: Option<bool>,
    pub priority: Option<String>,
    pub category: Option<String>,
    pub client_customer_code: Option<String>,
}

pub async fn create_todo(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<CreateTodoBody>,
) -> ApiResult<impl IntoResponse> {
    let id = sqlx::query_scalar::<_, i32>(
        "INSERT INTO todo_items
         (note, description, follow_up_date, completed, priority, category,
          client_customer_code, reminder_sent, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7, false, CURRENT_DATE, CURRENT_DATE)
         RETURNING id",
    )
    .bind(&body.note)
    .bind(body.description.as_deref())
    .bind(body.follow_up_date)
    .bind(body.completed.unwrap_or(false))
    .bind(body.priority.as_deref().unwrap_or("medium"))
    .bind(body.category.as_deref().unwrap_or("general"))
    .bind(body.client_customer_code.as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, TodoRow>(
        &format!("{} WHERE id = $1", TODO_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((StatusCode::CREATED, Json(json!(row))))
}

// ─── PUT /api/todos/:id ───────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateTodoBody {
    pub note: Option<String>,
    pub description: Option<String>,
    pub follow_up_date: Option<NaiveDate>,
    pub completed: Option<bool>,
    pub completed_at: Option<NaiveDate>,
    pub completed_by: Option<String>,
    pub priority: Option<String>,
    pub category: Option<String>,
    pub client_customer_code: Option<String>,
}

pub async fn update_todo(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateTodoBody>,
) -> ApiResult<impl IntoResponse> {
    // Verify exists
    let exists: bool = sqlx::query_scalar!("SELECT EXISTS(SELECT 1 FROM todo_items WHERE id = $1)", id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?
        .unwrap_or(false);

    if !exists {
        return Err(AppError::NotFound);
    }

    let mut qb: QueryBuilder<Postgres> =
        QueryBuilder::new("UPDATE todo_items SET updated_at = CURRENT_DATE");

    if let Some(ref v) = body.note {
        qb.push(", note = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.description {
        qb.push(", description = ").push_bind(v.clone());
    }
    if let Some(v) = body.follow_up_date {
        qb.push(", follow_up_date = ").push_bind(v);
    }
    if let Some(v) = body.completed {
        qb.push(", completed = ").push_bind(v);
        if v && body.completed_at.is_none() {
            qb.push(", completed_at = CURRENT_DATE");
        }
    }
    if let Some(v) = body.completed_at {
        qb.push(", completed_at = ").push_bind(v);
    }
    if let Some(ref v) = body.completed_by {
        qb.push(", completed_by = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.priority {
        qb.push(", priority = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.category {
        qb.push(", category = ").push_bind(v.clone());
    }
    if let Some(ref v) = body.client_customer_code {
        qb.push(", client_customer_code = ").push_bind(v.clone());
    }

    qb.push(" WHERE id = ").push_bind(id);
    qb.build().execute(&state.db).await.map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, TodoRow>(
        &format!("{} WHERE id = $1", TODO_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!(row)))
}

// ─── DELETE /api/todos/:id ────────────────────────────────────────────────────

pub async fn delete_todo(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<impl IntoResponse> {
    let result = sqlx::query!("DELETE FROM todo_items WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if result.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(StatusCode::NO_CONTENT)
}
