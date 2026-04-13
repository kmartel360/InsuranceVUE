use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    routing::{get, post},
};
use chrono::{NaiveDate, NaiveDateTime};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/activities", get(list_activities).post(create_activity))
        .route(
            "/api/activities/{id}",
            get(get_activity).put(update_activity).delete(delete_activity),
        )
        .route("/api/activities/bulk-close", post(bulk_close_activities))
        .route("/api/activities/bulk-open", post(bulk_open_activities))
        .route("/api/activities/statistics", get(activity_statistics))
}

// ─── Row type ─────────────────────────────────────────────────────────────────

#[derive(Debug, Serialize, sqlx::FromRow)]
pub struct ActivityRow {
    pub id: i32,
    pub activity_type: String,
    pub source: String,
    pub title: String,
    pub description: Option<String>,
    pub status: String,
    pub priority: String,
    pub client_customer_code: String,
    pub related_policy_id: Option<i32>,
    pub related_document_id: Option<i32>,
    pub created_by_user_id: Option<i32>,
    pub assigned_to_user_id: Option<i32>,
    pub closed_at: Option<NaiveDateTime>,
    pub closed_by_user_id: Option<i32>,
    pub follow_up_date: Option<NaiveDate>,
    pub reminder_sent: bool,
    pub created_at: NaiveDateTime,
    pub updated_at: Option<NaiveDateTime>,
    // Joined
    pub client_name: Option<String>,
}

const ACTIVITY_SELECT: &str =
    "SELECT a.id, a.activity_type, a.source, a.title, a.description,
            a.status, a.priority, a.client_customer_code,
            a.related_policy_id, a.related_document_id,
            a.created_by_user_id, a.assigned_to_user_id,
            a.closed_at, a.closed_by_user_id,
            a.follow_up_date, a.reminder_sent, a.created_at, a.updated_at,
            (c.first_name || ' ' || c.last_name) AS client_name
     FROM client_activities a
     LEFT JOIN client c ON c.customer_code = a.client_customer_code";

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub page: Option<i64>,
    #[serde(rename = "limit")]
    pub per_page: Option<i64>,
    pub sort: Option<String>,
    pub order: Option<String>,
    #[serde(rename = "filter[client_customer_code_eq]")]
    pub client_customer_code_eq: Option<String>,
    #[serde(rename = "filter[status_eq]")]
    pub status_eq: Option<String>,
    #[serde(rename = "filter[activity_type_eq]")]
    pub activity_type_eq: Option<String>,
    #[serde(rename = "filter[priority_eq]")]
    pub priority_eq: Option<String>,
}

// ─── GET /api/activities ──────────────────────────────────────────────────────

pub async fn list_activities(
    State(state): State<AppState>,
    _user: CurrentUser,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(50).clamp(1, 500);
    let offset = (page - 1) * per_page;

    let sort_field = match params.sort.as_deref().unwrap_or("created_at") {
        "follow_up_date" => "a.follow_up_date",
        "priority" => "a.priority",
        "status" => "a.status",
        "updated_at" => "a.updated_at",
        _ => "a.created_at",
    };
    let sort_order = if params.order.as_deref() == Some("asc") { "ASC" } else { "DESC" };
    let nulls = if sort_field == "a.follow_up_date" {
        "NULLS LAST"
    } else {
        ""
    };

    let mut conditions: Vec<String> = Vec::new();
    let mut binds: Vec<String> = Vec::new();

    if let Some(ref v) = params.client_customer_code_eq {
        binds.push(v.clone());
        conditions.push(format!("a.client_customer_code = ${}", binds.len()));
    }
    if let Some(ref v) = params.status_eq {
        binds.push(v.clone());
        conditions.push(format!("a.status = ${}", binds.len()));
    }
    if let Some(ref v) = params.activity_type_eq {
        binds.push(v.clone());
        conditions.push(format!("a.activity_type = ${}", binds.len()));
    }
    if let Some(ref v) = params.priority_eq {
        binds.push(v.clone());
        conditions.push(format!("a.priority = ${}", binds.len()));
    }

    let where_clause = if conditions.is_empty() {
        String::new()
    } else {
        format!(" WHERE {}", conditions.join(" AND "))
    };

    let count_sql = format!("SELECT COUNT(*) FROM client_activities a{}", where_clause);
    let select_sql = format!(
        "{}{} ORDER BY {} {} {} LIMIT {} OFFSET {}",
        ACTIVITY_SELECT, where_clause, sort_field, sort_order, nulls, per_page, offset
    );

    let total: i64 = {
        let mut q = sqlx::query_scalar(&count_sql);
        for b in &binds { q = q.bind(b); }
        q.fetch_one(&state.db).await.map_err(AppError::Database)?
    };

    let rows: Vec<ActivityRow> = {
        let mut q = sqlx::query_as(&select_sql);
        for b in &binds { q = q.bind(b); }
        q.fetch_all(&state.db).await.map_err(AppError::Database)?
    };

    // If pagination was requested return paginated envelope; otherwise plain array
    if params.page.is_some() || params.per_page.is_some() {
        Ok(Json(json!({
            "data": rows,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) / per_page,
        })))
    } else {
        Ok(Json(json!(rows)))
    }
}

// ─── GET /api/activities/:id ──────────────────────────────────────────────────

pub async fn get_activity(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<ActivityRow>> {
    let row = sqlx::query_as::<_, ActivityRow>(
        &format!("{} WHERE a.id = $1", ACTIVITY_SELECT),
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    Ok(Json(row))
}

// ─── POST /api/activities ─────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CreateActivityBody {
    pub activity_type: String,
    pub title: String,
    pub client_customer_code: String,
    pub description: Option<String>,
    pub source: Option<String>,
    pub status: Option<String>,
    pub priority: Option<String>,
    pub related_policy_id: Option<i32>,
    pub related_document_id: Option<i32>,
    pub follow_up_date: Option<NaiveDate>,
}

pub async fn create_activity(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<CreateActivityBody>,
) -> ApiResult<(StatusCode, Json<ActivityRow>)> {
    // Validate client exists
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)")
            .bind(&body.client_customer_code)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::BadRequest("Client not found".to_string()));
    }

    let source = body.source.as_deref().unwrap_or("manual");
    let status = body.status.as_deref().unwrap_or("open");
    let priority = body.priority.as_deref().unwrap_or("medium");

    let id: i32 = sqlx::query_scalar(
        "INSERT INTO client_activities
         (activity_type, source, title, description, status, priority,
          client_customer_code, related_policy_id, related_document_id,
          created_by_user_id, follow_up_date, reminder_sent, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,false,NOW(),NOW())
         RETURNING id",
    )
    .bind(&body.activity_type)
    .bind(source)
    .bind(&body.title)
    .bind(&body.description)
    .bind(status)
    .bind(priority)
    .bind(&body.client_customer_code)
    .bind(body.related_policy_id)
    .bind(body.related_document_id)
    .bind(user.id)
    .bind(body.follow_up_date)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ActivityRow>(
        &format!("{} WHERE a.id = $1", ACTIVITY_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok((StatusCode::CREATED, Json(row)))
}

// ─── PUT /api/activities/:id ──────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct UpdateActivityBody {
    pub activity_type: Option<String>,
    pub title: Option<String>,
    pub description: Option<String>,
    pub source: Option<String>,
    pub status: Option<String>,
    pub priority: Option<String>,
    pub related_policy_id: Option<i32>,
    pub follow_up_date: Option<NaiveDate>,
    pub reminder_sent: Option<bool>,
}

pub async fn update_activity(
    State(state): State<AppState>,
    user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateActivityBody>,
) -> ApiResult<Json<ActivityRow>> {
    // Fetch current row to check old status
    let current = sqlx::query!(
        "SELECT status FROM client_activities WHERE id = $1",
        id
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::NotFound)?;

    let old_status = current.status.as_str();
    let new_status = body.status.as_deref();

    let mut builder =
        sqlx::QueryBuilder::<sqlx::Postgres>::new("UPDATE client_activities SET updated_at = NOW()");

    if let Some(ref v) = body.activity_type  { builder.push(", activity_type = ");  builder.push_bind(v); }
    if let Some(ref v) = body.title          { builder.push(", title = ");          builder.push_bind(v); }
    if let Some(ref v) = body.description    { builder.push(", description = ");    builder.push_bind(v); }
    if let Some(ref v) = body.source         { builder.push(", source = ");         builder.push_bind(v); }
    if let Some(ref v) = body.priority       { builder.push(", priority = ");       builder.push_bind(v); }
    if let Some(ref v) = body.status         { builder.push(", status = ");         builder.push_bind(v); }
    if let Some(ref v) = body.follow_up_date { builder.push(", follow_up_date = "); builder.push_bind(*v); }
    if let Some(v)     = body.reminder_sent  { builder.push(", reminder_sent = ");  builder.push_bind(v); }
    if let Some(v)     = body.related_policy_id { builder.push(", related_policy_id = "); builder.push_bind(v); }

    // Status transition: open → closed sets closed_at + closed_by
    if new_status == Some("closed") && old_status != "closed" {
        builder.push(", closed_at = NOW(), closed_by_user_id = ");
        builder.push_bind(user.id);
    }
    // Status transition: closed → open clears closed fields
    if new_status == Some("open") && old_status == "closed" {
        builder.push(", closed_at = NULL, closed_by_user_id = NULL");
    }

    builder.push(" WHERE id = ");
    builder.push_bind(id);

    builder
        .build()
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    let row = sqlx::query_as::<_, ActivityRow>(
        &format!("{} WHERE a.id = $1", ACTIVITY_SELECT),
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(row))
}

// ─── DELETE /api/activities/:id ───────────────────────────────────────────────

pub async fn delete_activity(
    State(state): State<AppState>,
    _user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<StatusCode> {
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client_activities WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query!("DELETE FROM client_activities WHERE id = $1", id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(StatusCode::NO_CONTENT)
}

// ─── POST /api/activities/bulk-close ─────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct BulkBody {
    pub activity_ids: Vec<i32>,
}

pub async fn bulk_close_activities(
    State(state): State<AppState>,
    user: CurrentUser,
    Json(body): Json<BulkBody>,
) -> ApiResult<Json<Value>> {
    if body.activity_ids.is_empty() {
        return Err(AppError::BadRequest("No activity IDs provided".to_string()));
    }

    let result = sqlx::query!(
        "UPDATE client_activities
         SET status = 'closed', closed_at = NOW(), closed_by_user_id = $1, updated_at = NOW()
         WHERE id = ANY($2) AND status = 'open'",
        user.id,
        &body.activity_ids,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let closed_count = result.rows_affected();
    Ok(Json(json!({
        "message": format!("Successfully closed {} activities", closed_count),
        "closed_count": closed_count,
    })))
}

// ─── POST /api/activities/bulk-open ──────────────────────────────────────────

pub async fn bulk_open_activities(
    State(state): State<AppState>,
    _user: CurrentUser,
    Json(body): Json<BulkBody>,
) -> ApiResult<Json<Value>> {
    if body.activity_ids.is_empty() {
        return Err(AppError::BadRequest("No activity IDs provided".to_string()));
    }

    let result = sqlx::query!(
        "UPDATE client_activities
         SET status = 'open', closed_at = NULL, closed_by_user_id = NULL, updated_at = NOW()
         WHERE id = ANY($1) AND status = 'closed'",
        &body.activity_ids,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let opened_count = result.rows_affected();
    Ok(Json(json!({
        "message": format!("Successfully reopened {} activities", opened_count),
        "opened_count": opened_count,
    })))
}

// ─── GET /api/activities/statistics ──────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct TypeStat {
    activity_type: Option<String>,
    count: Option<i64>,
}

#[derive(Debug, sqlx::FromRow)]
struct PriorityStat {
    priority: Option<String>,
    count: Option<i64>,
}

pub async fn activity_statistics(
    State(state): State<AppState>,
    _user: CurrentUser,
) -> ApiResult<Json<Value>> {
    let total: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM client_activities")
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let open_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM client_activities WHERE status = 'open'")
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    let overdue_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM client_activities
         WHERE status = 'open' AND follow_up_date < CURRENT_DATE",
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let upcoming_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM client_activities
         WHERE status = 'open'
           AND follow_up_date >= CURRENT_DATE
           AND follow_up_date <= CURRENT_DATE + INTERVAL '7 days'",
    )
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let by_type: Vec<TypeStat> = sqlx::query_as(
        "SELECT activity_type, COUNT(*) AS count FROM client_activities GROUP BY activity_type",
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let by_priority: Vec<PriorityStat> = sqlx::query_as(
        "SELECT priority, COUNT(*) AS count FROM client_activities
         WHERE status = 'open' GROUP BY priority",
    )
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "total_activities": total,
        "open_activities": open_count,
        "closed_activities": total - open_count,
        "overdue_followups": overdue_count,
        "upcoming_followups": upcoming_count,
        "by_type": by_type.iter().map(|r| json!({
            "activity_type": r.activity_type,
            "count": r.count,
        })).collect::<Vec<_>>(),
        "by_priority": by_priority.iter().map(|r| json!({
            "priority": r.priority,
            "count": r.count,
        })).collect::<Vec<_>>(),
    })))
}
