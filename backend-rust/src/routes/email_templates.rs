use axum::{
    Json, Router,
    extract::{Path, Query, State},
    routing::{delete, get, post, put},
};
use chrono::NaiveDateTime;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        // Static routes BEFORE /{key}
        .route(
            "/api/email-templates/available-variables",
            get(list_available_variables),
        )
        .route(
            "/api/email-templates",
            get(list_email_templates).post(create_email_template),
        )
        .route(
            "/api/email-templates/{key}",
            get(get_email_template)
                .put(update_email_template)
                .delete(delete_email_template),
        )
        .route(
            "/api/email-templates/{key}/reset",
            post(reset_email_template),
        )
        .route(
            "/api/email-templates/{key}/preview",
            post(preview_email_template),
        )
}

// ─── Row + Params ─────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow, Serialize)]
struct EmailTemplateRow {
    id: i32,
    key: String,
    name: String,
    subject: String,
    body: String,
    is_system: bool,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
}

fn template_to_json(t: &EmailTemplateRow) -> Value {
    json!({
        "id": t.id,
        "key": t.key,
        "name": t.name,
        "subject": t.subject,
        "body": t.body,
        "is_system": t.is_system,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    })
}

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
}

#[derive(Debug, Deserialize)]
pub struct CreateEmailTemplate {
    pub key: String,
    pub name: Option<String>,
    pub subject: String,
    pub body: String,
}

#[derive(Debug, Deserialize)]
pub struct UpdateEmailTemplate {
    pub name: Option<String>,
    pub subject: Option<String>,
    pub body: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct PreviewParams {
    pub customer_code: Option<String>,
    pub policy_id: Option<i32>,
    pub use_sample_data: Option<bool>,
}

// System template defaults for reset
const SYSTEM_KEYS: &[&str] = &[
    "renewal",
    "crossSellAuto",
    "crossSellHome",
    "commercial",
    "referralRequest",
];

fn default_template(key: &str) -> Option<(&'static str, &'static str, &'static str)> {
    // (name, subject, body)
    match key {
        "renewal" => Some((
            "Policy Renewal Reminder",
            "Your policy is up for renewal",
            "Dear {{client_name}},\n\nYour policy {{policy_number}} is due for renewal on {{expiry_date}}.\n\nPlease contact us to discuss your renewal options.\n\nBest regards,\n{{agent_name}}",
        )),
        "crossSellAuto" => Some((
            "Auto Insurance Opportunity",
            "Protect your vehicle with auto insurance",
            "Dear {{client_name}},\n\nAs a valued client, we'd like to offer you a competitive auto insurance quote.\n\nContact us today to learn more.\n\nBest regards,\n{{agent_name}}",
        )),
        "crossSellHome" => Some((
            "Home Insurance Opportunity",
            "Protect your home with home insurance",
            "Dear {{client_name}},\n\nAs a valued client, we'd like to offer you a competitive home insurance quote.\n\nContact us today to learn more.\n\nBest regards,\n{{agent_name}}",
        )),
        "commercial" => Some((
            "Commercial Insurance",
            "Commercial insurance solutions for your business",
            "Dear {{client_name}},\n\nWe offer a full range of commercial insurance products to protect your business.\n\nContact us to discuss your business insurance needs.\n\nBest regards,\n{{agent_name}}",
        )),
        "referralRequest" => Some((
            "Referral Request",
            "We'd appreciate your referral",
            "Dear {{client_name}},\n\nThank you for being a valued client. We'd love to help your friends and family with their insurance needs.\n\nIf you know someone who could benefit from our services, please refer them to us.\n\nBest regards,\n{{agent_name}}",
        )),
        _ => None,
    }
}

// ─── Handlers ─────────────────────────────────────────────────────────────────

pub async fn list_available_variables() -> Json<Value> {
    Json(json!({
        "variables": [
            {"key": "{{client_name}}", "description": "Client full name"},
            {"key": "{{first_name}}", "description": "Client first name"},
            {"key": "{{last_name}}", "description": "Client last name"},
            {"key": "{{policy_number}}", "description": "Policy number"},
            {"key": "{{expiry_date}}", "description": "Policy expiry date"},
            {"key": "{{start_date}}", "description": "Policy start date"},
            {"key": "{{premium}}", "description": "Policy premium"},
            {"key": "{{insurance_company}}", "description": "Insurance company name"},
            {"key": "{{line_of_business}}", "description": "Line of business"},
            {"key": "{{agent_name}}", "description": "Agent full name"},
            {"key": "{{agent_email}}", "description": "Agent email"},
            {"key": "{{agent_phone}}", "description": "Agent phone"},
            {"key": "{{brokerage_name}}", "description": "Brokerage name"},
            {"key": "{{current_date}}", "description": "Today's date"},
        ]
    }))
}

pub async fn list_email_templates(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(25).min(100);
    let offset = (page - 1) * per_page;

    let total: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM email_template")
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, EmailTemplateRow>(
        "SELECT id, key, name, subject, body, is_system, created_at, updated_at
         FROM email_template
         ORDER BY is_system DESC, name ASC
         LIMIT $1 OFFSET $2",
    )
    .bind(per_page)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let templates: Vec<Value> = rows.iter().map(template_to_json).collect();
    Ok(Json(json!({
        "templates": templates,
        "total": total,
        "page": page,
        "per_page": per_page,
    })))
}

pub async fn get_email_template(
    State(state): State<AppState>,
    Path(key): Path<String>,
) -> ApiResult<Json<Value>> {
    let row = sqlx::query_as::<_, EmailTemplateRow>(
        "SELECT id, key, name, subject, body, is_system, created_at, updated_at
         FROM email_template WHERE key = $1",
    )
    .bind(&key)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    Ok(Json(template_to_json(&row)))
}

pub async fn create_email_template(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Json(body): Json<CreateEmailTemplate>,
) -> ApiResult<Json<Value>> {
    let name = body.name.unwrap_or_else(|| body.key.clone());

    let row = sqlx::query_as::<_, EmailTemplateRow>(
        "INSERT INTO email_template (key, name, subject, body, is_system, created_at, updated_at)
         VALUES ($1, $2, $3, $4, FALSE, NOW(), NOW())
         RETURNING id, key, name, subject, body, is_system, created_at, updated_at",
    )
    .bind(&body.key)
    .bind(&name)
    .bind(&body.subject)
    .bind(&body.body)
    .fetch_one(&state.db)
    .await
    .map_err(|e| {
        if e.to_string().contains("unique") || e.to_string().contains("duplicate") {
            AppError::Conflict(format!("Email template with key '{}' already exists", body.key))
        } else {
            AppError::Database(e)
        }
    })?;

    Ok(Json(template_to_json(&row)))
}

pub async fn update_email_template(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(key): Path<String>,
    Json(body): Json<UpdateEmailTemplate>,
) -> ApiResult<Json<Value>> {
    // Verify exists
    let existing = sqlx::query_as::<_, EmailTemplateRow>(
        "SELECT id, key, name, subject, body, is_system, created_at, updated_at
         FROM email_template WHERE key = $1",
    )
    .bind(&key)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let name = body.name.unwrap_or(existing.name);
    let subject = body.subject.unwrap_or(existing.subject);
    let body_text = body.body.unwrap_or(existing.body);

    let row = sqlx::query_as::<_, EmailTemplateRow>(
        "UPDATE email_template
         SET name = $1, subject = $2, body = $3, updated_at = NOW()
         WHERE key = $4
         RETURNING id, key, name, subject, body, is_system, created_at, updated_at",
    )
    .bind(&name)
    .bind(&subject)
    .bind(&body_text)
    .bind(&key)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(template_to_json(&row)))
}

pub async fn delete_email_template(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(key): Path<String>,
) -> ApiResult<Json<Value>> {
    let existing = sqlx::query_as::<_, EmailTemplateRow>(
        "SELECT id, key, name, subject, body, is_system, created_at, updated_at
         FROM email_template WHERE key = $1",
    )
    .bind(&key)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    if existing.is_system {
        return Err(AppError::BadRequest(
            "System templates cannot be deleted".into(),
        ));
    }

    sqlx::query("DELETE FROM email_template WHERE key = $1")
        .bind(&key)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({"success": true, "message": "Template deleted"})))
}

pub async fn reset_email_template(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(key): Path<String>,
) -> ApiResult<Json<Value>> {
    if !SYSTEM_KEYS.contains(&key.as_str()) {
        return Err(AppError::BadRequest(format!(
            "'{key}' is not a system template"
        )));
    }
    let (name, subject, body) = default_template(&key)
        .ok_or_else(|| AppError::NotFound)?;

    let row = sqlx::query_as::<_, EmailTemplateRow>(
        "INSERT INTO email_template (key, name, subject, body, is_system, created_at, updated_at)
         VALUES ($1, $2, $3, $4, TRUE, NOW(), NOW())
         ON CONFLICT (key) DO UPDATE
         SET name = EXCLUDED.name, subject = EXCLUDED.subject,
             body = EXCLUDED.body, is_system = TRUE, updated_at = NOW()
         RETURNING id, key, name, subject, body, is_system, created_at, updated_at",
    )
    .bind(key)
    .bind(name)
    .bind(subject)
    .bind(body)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(template_to_json(&row)))
}

pub async fn preview_email_template(
    State(state): State<AppState>,
    Path(key): Path<String>,
    Json(params): Json<PreviewParams>,
) -> ApiResult<Json<Value>> {
    let tmpl = sqlx::query_as::<_, EmailTemplateRow>(
        "SELECT id, key, name, subject, body, is_system, created_at, updated_at
         FROM email_template WHERE key = $1",
    )
    .bind(&key)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    // Resolve substitution variables
    let use_sample = params.use_sample_data.unwrap_or(false);

    // Build variable map from real data or sample data
    let mut vars: std::collections::HashMap<&str, String> = std::collections::HashMap::new();

    if use_sample || params.customer_code.is_none() {
        // Sample data
        vars.insert("{{client_name}}", "John Smith".into());
        vars.insert("{{first_name}}", "John".into());
        vars.insert("{{last_name}}", "Smith".into());
        vars.insert("{{policy_number}}", "HO-2024-00123".into());
        vars.insert("{{expiry_date}}", "2025-06-30".into());
        vars.insert("{{start_date}}", "2024-07-01".into());
        vars.insert("{{premium}}", "$1,250.00".into());
        vars.insert("{{insurance_company}}", "Intact Insurance".into());
        vars.insert("{{line_of_business}}", "Home".into());
        vars.insert("{{agent_name}}", "Jane Doe".into());
        vars.insert("{{agent_email}}", "jane.doe@brokerage.com".into());
        vars.insert("{{agent_phone}}", "(555) 123-4567".into());
        vars.insert("{{brokerage_name}}", "Your Brokerage Inc.".into());
    } else if let Some(code) = &params.customer_code {
        // Try to fetch real client info
        #[derive(Debug, sqlx::FromRow)]
        struct ClientPreviewRow {
            name: Option<String>,
            first_name: Option<String>,
            last_name: Option<String>,
        }
        if let Ok(Some(c)) = sqlx::query_as::<_, ClientPreviewRow>(
            "SELECT name, first_name, last_name FROM client WHERE customer_code = $1",
        )
        .bind(code)
        .fetch_optional(&state.db)
        .await
        {
            vars.insert("{{client_name}}", c.name.unwrap_or_default());
            vars.insert("{{first_name}}", c.first_name.unwrap_or_default());
            vars.insert("{{last_name}}", c.last_name.unwrap_or_default());
        }
    }

    vars.entry("{{current_date}}")
        .or_insert_with(|| chrono::Local::now().format("%Y-%m-%d").to_string());

    // Substitute all variables
    let mut subject = tmpl.subject.clone();
    let mut body = tmpl.body.clone();
    for (placeholder, value) in &vars {
        subject = subject.replace(placeholder, value);
        body = body.replace(placeholder, value);
    }

    Ok(Json(json!({
        "key": tmpl.key,
        "name": tmpl.name,
        "subject": subject,
        "body": body,
    })))
}
