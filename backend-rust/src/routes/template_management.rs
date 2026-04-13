use axum::{
    Json, Router,
    extract::{Multipart, Path, Query, State},
    routing::{delete, get, post, put},
};
use chrono::NaiveDateTime;
use serde::Deserialize;
use serde_json::{json, Value};
use std::path::PathBuf;
use tokio::fs;
use uuid::Uuid;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        // ── CommApp Document Templates ──────────────────────────────────────
        .route(
            "/api/template-management/templates",
            get(list_commapp_templates).post(upload_commapp_template),
        )
        .route(
            "/api/template-management/templates/{id}/placeholders",
            post(refresh_placeholders),
        )
        .route(
            "/api/template-management/templates/{id}",
            get(get_commapp_template)
                .put(update_commapp_template)
                .delete(delete_commapp_template),
        )
        // ── Section Library ─────────────────────────────────────────────────
        .route(
            "/api/template-management/section-library",
            get(list_section_library).post(create_section),
        )
        .route(
            "/api/template-management/section-library/{id}/usage",
            get(get_section_usage),
        )
        .route(
            "/api/template-management/section-library/{id}",
            get(get_section)
                .put(update_section)
                .delete(delete_section),
        )
        // ── Components (Wizard Steps) ────────────────────────────────────────
        .route(
            "/api/template-management/components",
            get(list_components).post(create_component),
        )
        .route(
            "/api/template-management/components/{id}/components",
            get(get_component_sections),
        )
        .route(
            "/api/template-management/components/{component_id}/sections/{section_id}",
            post(link_section_to_component).delete(unlink_section_from_component),
        )
        .route(
            "/api/template-management/components/{id}",
            get(get_component).put(update_component).delete(delete_component),
        )
        // ── Coverage Types ───────────────────────────────────────────────────
        .route(
            "/api/template-management/coverages",
            get(list_coverages).post(create_coverage),
        )
        .route(
            "/api/template-management/coverages/{id}",
            get(get_coverage).put(update_coverage).delete(delete_coverage),
        )
        // ── Application Types ── IMPORTANT: /code/{code} BEFORE /{id} ───────
        .route(
            "/api/template-management/application-types",
            get(list_application_types).post(create_application_type),
        )
        .route(
            "/api/template-management/application-types/code/{code}",
            get(get_application_type_by_code),
        )
        .route(
            "/api/template-management/application-types/{id}/placeholder-reference",
            get(get_placeholder_reference),
        )
        .route(
            "/api/template-management/application-types/{id}",
            get(get_application_type)
                .put(update_application_type)
                .delete(delete_application_type),
        )
        // ── Validation Utilities ─────────────────────────────────────────────
        .route(
            "/api/template-management/validate/section/{code}",
            post(validate_section_data),
        )
        .route(
            "/api/template-management/validate/application/{id}",
            post(validate_application_data),
        )
        .route(
            "/api/template-management/section-schema/{code}",
            get(get_section_schema),
        )
}

// ─── CommApp Document Template rows ──────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct CommAppTemplateRow {
    id: i32,
    name: String,
    description: Option<String>,
    category: Option<String>,
    file_path: String,
    file_size: Option<i32>,
    mime_type: Option<String>,
    version: i32,
    is_active: bool,
    parent_template_id: Option<i32>,
    placeholder_count: Option<i32>,
    placeholders: Option<Value>,
    uploaded_by: Option<String>,
    uploaded_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
}

fn commapp_template_to_json(t: &CommAppTemplateRow) -> Value {
    json!({
        "id": t.id,
        "name": t.name,
        "description": t.description,
        "category": t.category,
        "file_path": t.file_path,
        "file_size": t.file_size,
        "mime_type": t.mime_type,
        "version": t.version,
        "is_active": t.is_active,
        "parent_template_id": t.parent_template_id,
        "placeholder_count": t.placeholder_count.unwrap_or(0),
        "placeholders": t.placeholders.clone().unwrap_or(json!([])),
        "uploaded_by": t.uploaded_by,
        "uploaded_at": t.uploaded_at,
        "updated_at": t.updated_at,
    })
}

// ─── FormComponent rows ───────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct FormComponentRow {
    id: i32,
    code: String,
    name: String,
    description: Option<String>,
    section_type: Option<String>,
    vue_component_name: Option<String>,
    field_schema: Option<Value>,
    placeholder_map: Option<Value>,
    usage_count: Option<i32>,
    used_in_components: Option<Value>,
    icon: Option<String>,
    default_props: Option<Value>,
    is_active: bool,
    created_at: NaiveDateTime,
    updated_at: NaiveDateTime,
}

fn form_component_to_json(c: &FormComponentRow) -> Value {
    json!({
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "description": c.description,
        "section_type": c.section_type,
        "vue_component_name": c.vue_component_name,
        "field_schema": c.field_schema.clone().unwrap_or(json!({})),
        "placeholder_map": c.placeholder_map.clone().unwrap_or(json!({})),
        "usage_count": c.usage_count.unwrap_or(0),
        "used_in_components": c.used_in_components.clone().unwrap_or(json!([])),
        "icon": c.icon,
        "default_props": c.default_props,
        "is_active": c.is_active,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    })
}

// ─── WizardStep rows ──────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct WizardStepRow {
    id: i32,
    code: String,
    name: String,
    description: Option<String>,
    category: Option<String>,
    placeholder_map: Option<Value>,
    depends_on_components: Option<Value>,
    icon: Option<String>,
    order_priority: i32,
    is_active: bool,
    created_at: NaiveDateTime,
    updated_at: NaiveDateTime,
}

fn wizard_step_to_json(s: &WizardStepRow) -> Value {
    json!({
        "id": s.id,
        "code": s.code,
        "name": s.name,
        "description": s.description,
        "category": s.category,
        "placeholder_map": s.placeholder_map.clone().unwrap_or(json!({})),
        "depends_on_components": s.depends_on_components.clone().unwrap_or(json!([])),
        "icon": s.icon,
        "order_priority": s.order_priority,
        "is_active": s.is_active,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    })
}

// ─── CoverageType rows ────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct CoverageTypeRow {
    id: i32,
    code: String,
    name: String,
    description: Option<String>,
    category: Option<String>,
    section_ids: Option<Value>,
    section_order: Option<Value>,
    placeholder_map: Option<Value>,
    is_standalone: bool,
    requires_coverages: Option<Value>,
    conflicts_with: Option<Value>,
    icon: Option<String>,
    order_priority: i32,
    is_active: bool,
    created_at: NaiveDateTime,
}

fn coverage_type_to_json(c: &CoverageTypeRow) -> Value {
    json!({
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "description": c.description,
        "category": c.category,
        "section_ids": c.section_ids.clone().unwrap_or(json!([])),
        "section_order": c.section_order.clone().unwrap_or(json!([])),
        "placeholder_map": c.placeholder_map.clone().unwrap_or(json!({})),
        "is_standalone": c.is_standalone,
        "requires_coverages": c.requires_coverages.clone().unwrap_or(json!([])),
        "conflicts_with": c.conflicts_with.clone().unwrap_or(json!([])),
        "icon": c.icon,
        "order_priority": c.order_priority,
        "is_active": c.is_active,
        "created_at": c.created_at,
    })
}

// ─── ApplicationType rows ─────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct ApplicationTypeRow {
    id: i32,
    code: String,
    name: String,
    description: Option<String>,
    template_id: Option<i32>,
    enabled_components: Option<Value>,
    required_components: Option<Value>,
    optional_components: Option<Value>,
    available_coverages: Option<Value>,
    default_coverages: Option<Value>,
    step_order: Option<Value>,
    wizard_config: Option<Value>,
    is_active: bool,
    created_at: NaiveDateTime,
    updated_at: NaiveDateTime,
}

fn app_type_to_json(t: &ApplicationTypeRow) -> Value {
    json!({
        "id": t.id,
        "code": t.code,
        "name": t.name,
        "description": t.description,
        "template_id": t.template_id,
        "enabled_components": t.enabled_components.clone().unwrap_or(json!([])),
        "required_components": t.required_components.clone().unwrap_or(json!([])),
        "optional_components": t.optional_components.clone().unwrap_or(json!([])),
        "available_coverages": t.available_coverages.clone().unwrap_or(json!([])),
        "default_coverages": t.default_coverages.clone().unwrap_or(json!([])),
        "step_order": t.step_order,
        "wizard_config": t.wizard_config,
        "is_active": t.is_active,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    })
}

// ─── Pagination params ────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub category: Option<String>,
    pub section_type: Option<String>,
    pub is_active: Option<String>,
    pub page: Option<i64>,
    pub limit: Option<i64>,
}

// ─── CommApp Document Template handlers ──────────────────────────────────────

pub async fn list_commapp_templates(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let limit = params.limit.unwrap_or(50).min(200);
    let offset = (page - 1) * limit;

    let mut conds = vec!["1=1".to_string()];
    if let Some(cat) = &params.category {
        conds.push(format!("category = '{cat}'"));
    }
    if let Some(active) = &params.is_active {
        let b = active != "false";
        conds.push(format!("is_active = {b}"));
    }
    let where_sql = conds.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM commapp_document_templates WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, CommAppTemplateRow>(&format!(
        "SELECT id, name, description, category, file_path, file_size, mime_type, version,
                is_active, parent_template_id, placeholder_count, placeholders,
                uploaded_by, uploaded_at, updated_at
         FROM commapp_document_templates WHERE {where_sql}
         ORDER BY uploaded_at DESC LIMIT $1 OFFSET $2"
    ))
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let templates: Vec<Value> = rows.iter().map(commapp_template_to_json).collect();
    Ok(Json(json!({ "templates": templates, "total": total, "page": page, "limit": limit })))
}

pub async fn get_commapp_template(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let t = fetch_commapp_template(&state, id).await?;
    Ok(Json(commapp_template_to_json(&t)))
}

pub async fn upload_commapp_template(
    State(state): State<AppState>,
    current_user: CurrentUser,
    mut multipart: Multipart,
) -> ApiResult<Json<Value>> {
    let mut file_bytes: Option<Vec<u8>> = None;
    let mut original_filename: Option<String> = None;
    let mut name: Option<String> = None;
    let mut description: Option<String> = None;
    let mut category = "commercial_application".to_string();

    while let Some(field) = multipart.next_field().await.map_err(|e| {
        AppError::BadRequest(format!("Multipart error: {e}"))
    })? {
        let field_name = field.name().unwrap_or("").to_string();
        match field_name.as_str() {
            "file" => {
                original_filename = field.file_name().map(String::from);
                file_bytes = Some(
                    field.bytes().await.map_err(|e| AppError::BadRequest(format!("{e}")))?.to_vec()
                );
            }
            "name" => { name = Some(field.text().await.unwrap_or_default()); }
            "description" => { description = Some(field.text().await.unwrap_or_default()); }
            "category" => { category = field.text().await.unwrap_or_else(|_| "commercial_application".into()); }
            _ => {}
        }
    }

    let file_bytes = file_bytes.ok_or_else(|| AppError::BadRequest("No file provided".into()))?;
    let original_filename = original_filename.ok_or_else(|| AppError::BadRequest("No filename".into()))?;
    let template_name = name.ok_or_else(|| AppError::BadRequest("Template name is required".into()))?;

    if !original_filename.ends_with(".docx") {
        return Err(AppError::BadRequest("Only .docx files are supported".into()));
    }

    let stored_name = format!("{}.docx", Uuid::new_v4());
    let dir = PathBuf::from("instance/document_templates");
    fs::create_dir_all(&dir).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Dir create error: {e}"))
    })?;
    let file_path = dir.join(&stored_name);
    let file_path_str = file_path.to_string_lossy().to_string();
    let file_size = file_bytes.len() as i32;

    // Extract placeholders
    let placeholders = extract_placeholders_simple(&file_bytes);
    let placeholder_count = placeholders.len() as i32;
    let placeholders_json = json!(placeholders);

    fs::write(&file_path, &file_bytes).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("File write error: {e}"))
    })?;

    let row = sqlx::query_as::<_, CommAppTemplateRow>(
        "INSERT INTO commapp_document_templates
             (name, description, category, file_path, file_size, mime_type, version,
              is_active, placeholder_count, placeholders, uploaded_by, uploaded_at, updated_at)
         VALUES ($1, $2, $3, $4, $5,
                 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                 1, TRUE, $6, $7, $8, NOW(), NOW())
         RETURNING id, name, description, category, file_path, file_size, mime_type, version,
                   is_active, parent_template_id, placeholder_count, placeholders,
                   uploaded_by, uploaded_at, updated_at",
    )
    .bind(&template_name)
    .bind(description.as_deref())
    .bind(&category)
    .bind(&file_path_str)
    .bind(file_size)
    .bind(placeholder_count)
    .bind(placeholders_json)
    .bind(&current_user.email)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(commapp_template_to_json(&row)))
}

pub async fn refresh_placeholders(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let t = fetch_commapp_template(&state, id).await?;

    let bytes = fs::read(&t.file_path).await.map_err(|_| AppError::NotFound)?;

    let placeholders = extract_placeholders_simple(&bytes);
    let count = placeholders.len() as i32;
    let ph_json = json!(placeholders);

    let updated = sqlx::query_as::<_, CommAppTemplateRow>(
        "UPDATE commapp_document_templates
         SET placeholder_count = $1, placeholders = $2, updated_at = NOW()
         WHERE id = $3
         RETURNING id, name, description, category, file_path, file_size, mime_type, version,
                   is_active, parent_template_id, placeholder_count, placeholders,
                   uploaded_by, uploaded_at, updated_at",
    )
    .bind(count)
    .bind(ph_json.clone())
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "template": commapp_template_to_json(&updated),
        "extracted_count": count,
        "placeholders": ph_json,
    })))
}

pub async fn update_commapp_template(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_commapp_template(&state, id).await?;

    let name = body["name"].as_str().unwrap_or(&existing.name).to_string();
    let description = body["description"].as_str().map(String::from).or(existing.description);
    let category = body["category"].as_str().map(String::from).or(existing.category);
    let is_active = body["is_active"].as_bool().unwrap_or(existing.is_active);

    let updated = sqlx::query_as::<_, CommAppTemplateRow>(
        "UPDATE commapp_document_templates
         SET name=$1, description=$2, category=$3, is_active=$4, updated_at=NOW()
         WHERE id=$5
         RETURNING id, name, description, category, file_path, file_size, mime_type, version,
                   is_active, parent_template_id, placeholder_count, placeholders,
                   uploaded_by, uploaded_at, updated_at",
    )
    .bind(&name)
    .bind(description.as_deref())
    .bind(category.as_deref())
    .bind(is_active)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(commapp_template_to_json(&updated)))
}

pub async fn delete_commapp_template(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let _ = fetch_commapp_template(&state, id).await?;
    sqlx::query(
        "UPDATE commapp_document_templates SET is_active = FALSE WHERE id = $1",
    )
    .bind(id)
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;
    Ok(Json(json!({ "message": "Template deactivated successfully" })))
}

async fn fetch_commapp_template(state: &AppState, id: i32) -> ApiResult<CommAppTemplateRow> {
    sqlx::query_as::<_, CommAppTemplateRow>(
        "SELECT id, name, description, category, file_path, file_size, mime_type, version,
                is_active, parent_template_id, placeholder_count, placeholders,
                uploaded_by, uploaded_at, updated_at
         FROM commapp_document_templates WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

// ─── Section Library handlers ─────────────────────────────────────────────────

pub async fn list_section_library(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let limit = params.limit.unwrap_or(50).min(200);
    let offset = (page - 1) * limit;

    let mut conds = vec!["1=1".to_string()];
    if let Some(st) = &params.section_type {
        conds.push(format!("section_type = '{st}'"));
    }
    if let Some(active) = &params.is_active {
        let b = active != "false";
        conds.push(format!("is_active = {b}"));
    }
    let where_sql = conds.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM commapp_form_components WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, FormComponentRow>(&format!(
        "SELECT id, code, name, description, section_type, vue_component_name,
                field_schema, placeholder_map, usage_count, used_in_components,
                icon, default_props, is_active, created_at, updated_at
         FROM commapp_form_components WHERE {where_sql}
         ORDER BY code ASC LIMIT $1 OFFSET $2"
    ))
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let components: Vec<Value> = rows.iter().map(form_component_to_json).collect();
    Ok(Json(json!({ "components": components, "total": total, "page": page, "limit": limit })))
}

pub async fn get_section(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let c = fetch_form_component(&state, id).await?;
    Ok(Json(form_component_to_json(&c)))
}

pub async fn create_section(
    State(state): State<AppState>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let code = body["code"].as_str().ok_or_else(|| AppError::BadRequest("code is required".into()))?;
    let name = body["name"].as_str().ok_or_else(|| AppError::BadRequest("name is required".into()))?;
    let description = body["description"].as_str();
    let section_type = body["section_type"].as_str();
    let vue_component_name = body["vue_component_name"].as_str();
    let field_schema = body.get("field_schema").cloned();
    let icon = body["icon"].as_str();
    let default_props = body.get("default_props").cloned();
    let field_schema_str = field_schema.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "{}".into())).unwrap_or_else(|| "{}".into());

    let row = sqlx::query_as::<_, FormComponentRow>(
        "INSERT INTO commapp_form_components
             (code, name, description, section_type, vue_component_name, field_schema,
              icon, default_props, is_active, usage_count, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,TRUE,0,NOW(),NOW())
         RETURNING id, code, name, description, section_type, vue_component_name,
                   field_schema, placeholder_map, usage_count, used_in_components,
                   icon, default_props, is_active, created_at, updated_at",
    )
    .bind(code)
    .bind(name)
    .bind(description)
    .bind(section_type)
    .bind(vue_component_name)
    .bind(field_schema_str)
    .bind(icon)
    .bind(default_props.as_ref().map(|v| serde_json::to_string(v).ok()).flatten().as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(form_component_to_json(&row)))
}

pub async fn update_section(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_form_component(&state, id).await?;

    let name = body["name"].as_str().unwrap_or(&existing.name).to_string();
    let description = body["description"].as_str().map(String::from).or(existing.description);
    let section_type = body["section_type"].as_str().map(String::from).or(existing.section_type);
    let vue_name = body["vue_component_name"].as_str().map(String::from).or(existing.vue_component_name);
    let icon = body["icon"].as_str().map(String::from).or(existing.icon);
    let is_active = body["is_active"].as_bool().unwrap_or(existing.is_active);
    let field_schema = body.get("field_schema").cloned()
        .or(existing.field_schema);
    let field_schema_str = field_schema.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "{}".into())).unwrap_or_else(|| "{}".into());

    let row = sqlx::query_as::<_, FormComponentRow>(
        "UPDATE commapp_form_components
         SET name=$1, description=$2, section_type=$3, vue_component_name=$4,
             field_schema=$5, icon=$6, is_active=$7, updated_at=NOW()
         WHERE id=$8
         RETURNING id, code, name, description, section_type, vue_component_name,
                   field_schema, placeholder_map, usage_count, used_in_components,
                   icon, default_props, is_active, created_at, updated_at",
    )
    .bind(&name)
    .bind(description.as_deref())
    .bind(section_type.as_deref())
    .bind(vue_name.as_deref())
    .bind(&field_schema_str)
    .bind(icon.as_deref())
    .bind(is_active)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(form_component_to_json(&row)))
}

pub async fn delete_section(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let _ = fetch_form_component(&state, id).await?;
    sqlx::query("UPDATE commapp_form_components SET is_active = FALSE WHERE id = $1")
        .bind(id).execute(&state.db).await.map_err(AppError::Database)?;
    Ok(Json(json!({ "message": "Component deactivated successfully" })))
}

pub async fn get_section_usage(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let component = fetch_form_component(&state, id).await?;

    #[derive(sqlx::FromRow)]
    struct LinkRow {
        wizard_step_id: i32,
        is_required: bool,
        order_position: i32,
    }
    let links = sqlx::query_as::<_, LinkRow>(
        "SELECT wizard_step_id, is_required, order_position
         FROM commapp_step_components WHERE form_component_id = $1",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut sections = vec![];
    for link in &links {
        #[derive(sqlx::FromRow)]
        struct StepBrief { id: i32, code: String, name: String }
        if let Some(s) = sqlx::query_as::<_, StepBrief>(
            "SELECT id, code, name FROM commapp_wizard_steps WHERE id = $1",
        )
        .bind(link.wizard_step_id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?
        {
            sections.push(json!({
                "section_id": s.id,
                "section_code": s.code,
                "section_name": s.name,
                "is_required": link.is_required,
                "order_position": link.order_position,
            }));
        }
    }

    Ok(Json(json!({
        "component_id": component.id,
        "component_code": component.code,
        "component_name": component.name,
        "usage_count": sections.len(),
        "used_in_components": sections,
    })))
}

async fn fetch_form_component(state: &AppState, id: i32) -> ApiResult<FormComponentRow> {
    sqlx::query_as::<_, FormComponentRow>(
        "SELECT id, code, name, description, section_type, vue_component_name,
                field_schema, placeholder_map, usage_count, used_in_components,
                icon, default_props, is_active, created_at, updated_at
         FROM commapp_form_components WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

// ─── Components (Wizard Steps) handlers ──────────────────────────────────────

pub async fn list_components(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let limit = params.limit.unwrap_or(50).min(200);
    let offset = (page - 1) * limit;

    let mut conds = vec!["1=1".to_string()];
    if let Some(cat) = &params.category {
        conds.push(format!("category = '{cat}'"));
    }
    if let Some(active) = &params.is_active {
        let b = active != "false";
        conds.push(format!("is_active = {b}"));
    }
    let where_sql = conds.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM commapp_wizard_steps WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, WizardStepRow>(&format!(
        "SELECT id, code, name, description, category, placeholder_map,
                depends_on_components, icon, order_priority, is_active, created_at, updated_at
         FROM commapp_wizard_steps WHERE {where_sql}
         ORDER BY order_priority ASC LIMIT $1 OFFSET $2"
    ))
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let steps: Vec<Value> = rows.iter().map(wizard_step_to_json).collect();
    Ok(Json(json!({ "steps": steps, "total": total, "page": page, "limit": limit })))
}

pub async fn get_component(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let s = fetch_wizard_step(&state, id).await?;
    Ok(Json(wizard_step_to_json(&s)))
}

pub async fn get_component_sections(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let parent = fetch_wizard_step(&state, id).await?;

    #[derive(sqlx::FromRow)]
    struct LinkRow {
        form_component_id: i32,
        order_position: i32,
        is_required: bool,
        conditional_logic: Option<Value>,
    }
    let links = sqlx::query_as::<_, LinkRow>(
        "SELECT form_component_id, order_position, is_required, conditional_logic
         FROM commapp_step_components WHERE wizard_step_id = $1
         ORDER BY order_position ASC",
    )
    .bind(id)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let mut result = vec![];
    for link in &links {
        if let Ok(child) = fetch_form_component(&state, link.form_component_id).await {
            let mut item = form_component_to_json(&child);
            item["component_id"] = json!(child.id);
            item["order_position"] = json!(link.order_position);
            item["is_required"] = json!(link.is_required);
            item["conditional_logic"] = link.conditional_logic.clone().unwrap_or(json!(null));
            result.push(item);
        }
    }

    Ok(Json(json!({
        "section_id": parent.id,
        "section_code": parent.code,
        "section_name": parent.name,
        "components": result,
    })))
}

pub async fn create_component(
    State(state): State<AppState>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let code = body["code"].as_str().ok_or_else(|| AppError::BadRequest("code is required".into()))?;
    let name = body["name"].as_str().ok_or_else(|| AppError::BadRequest("name is required".into()))?;
    let description = body["description"].as_str();
    let category = body["category"].as_str();
    let icon = body["icon"].as_str();
    let order_priority = body["order_priority"].as_i64().unwrap_or(100) as i32;

    let row = sqlx::query_as::<_, WizardStepRow>(
        "INSERT INTO commapp_wizard_steps
             (code, name, description, category, icon, order_priority, is_active, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,TRUE,NOW(),NOW())
         RETURNING id, code, name, description, category, placeholder_map,
                   depends_on_components, icon, order_priority, is_active, created_at, updated_at",
    )
    .bind(code)
    .bind(name)
    .bind(description)
    .bind(category)
    .bind(icon)
    .bind(order_priority)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(wizard_step_to_json(&row)))
}

pub async fn update_component(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_wizard_step(&state, id).await?;

    let name = body["name"].as_str().unwrap_or(&existing.name).to_string();
    let description = body["description"].as_str().map(String::from).or(existing.description);
    let category = body["category"].as_str().map(String::from).or(existing.category);
    let icon = body["icon"].as_str().map(String::from).or(existing.icon);
    let order_priority = body["order_priority"].as_i64().map(|v| v as i32).unwrap_or(existing.order_priority);
    let is_active = body["is_active"].as_bool().unwrap_or(existing.is_active);

    let row = sqlx::query_as::<_, WizardStepRow>(
        "UPDATE commapp_wizard_steps
         SET name=$1, description=$2, category=$3, icon=$4,
             order_priority=$5, is_active=$6, updated_at=NOW()
         WHERE id=$7
         RETURNING id, code, name, description, category, placeholder_map,
                   depends_on_components, icon, order_priority, is_active, created_at, updated_at",
    )
    .bind(&name)
    .bind(description.as_deref())
    .bind(category.as_deref())
    .bind(icon.as_deref())
    .bind(order_priority)
    .bind(is_active)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(wizard_step_to_json(&row)))
}

pub async fn delete_component(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let _ = fetch_wizard_step(&state, id).await?;
    sqlx::query("UPDATE commapp_wizard_steps SET is_active = FALSE WHERE id = $1")
        .bind(id).execute(&state.db).await.map_err(AppError::Database)?;
    Ok(Json(json!({ "message": "Section deactivated successfully" })))
}

#[derive(Debug, Deserialize)]
pub struct LinkBody {
    pub order_position: Option<i32>,
    pub is_required: Option<bool>,
    pub conditional_logic: Option<Value>,
}

pub async fn link_section_to_component(
    State(state): State<AppState>,
    Path((component_id, section_id)): Path<(i32, i32)>,
    Json(body): Json<Option<LinkBody>>,
) -> ApiResult<Json<Value>> {
    // Verify both exist
    let _ = fetch_wizard_step(&state, component_id).await?;
    let _ = fetch_form_component(&state, section_id).await?;

    let order_pos = body.as_ref().and_then(|b| b.order_position).unwrap_or(0);
    let is_required = body.as_ref().and_then(|b| b.is_required).unwrap_or(false);
    let cond_logic = body.as_ref().and_then(|b| b.conditional_logic.clone());
    let cond_str = cond_logic.as_ref().map(|v| serde_json::to_string(v).ok()).flatten();

    #[derive(sqlx::FromRow)]
    struct LinkRow { id: i32, wizard_step_id: i32, form_component_id: i32, order_position: i32, is_required: bool }

    // Upsert
    let row = sqlx::query_as::<_, LinkRow>(
        "INSERT INTO commapp_step_components
             (wizard_step_id, form_component_id, order_position, is_required, conditional_logic)
         VALUES ($1, $2, $3, $4, $5)
         ON CONFLICT (wizard_step_id, form_component_id)
         DO UPDATE SET order_position = EXCLUDED.order_position,
                       is_required = EXCLUDED.is_required,
                       conditional_logic = EXCLUDED.conditional_logic
         RETURNING id, wizard_step_id, form_component_id, order_position, is_required",
    )
    .bind(component_id)
    .bind(section_id)
    .bind(order_pos)
    .bind(is_required)
    .bind(cond_str.as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "id": row.id,
        "wizard_step_id": row.wizard_step_id,
        "form_component_id": row.form_component_id,
        "order_position": row.order_position,
        "is_required": row.is_required,
    })))
}

pub async fn unlink_section_from_component(
    State(state): State<AppState>,
    Path((component_id, section_id)): Path<(i32, i32)>,
) -> ApiResult<Json<Value>> {
    let result = sqlx::query(
        "DELETE FROM commapp_step_components WHERE wizard_step_id = $1 AND form_component_id = $2",
    )
    .bind(component_id)
    .bind(section_id)
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    if result.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }
    Ok(Json(json!({ "message": "Section unlinked successfully" })))
}

async fn fetch_wizard_step(state: &AppState, id: i32) -> ApiResult<WizardStepRow> {
    sqlx::query_as::<_, WizardStepRow>(
        "SELECT id, code, name, description, category, placeholder_map,
                depends_on_components, icon, order_priority, is_active, created_at, updated_at
         FROM commapp_wizard_steps WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

// ─── Coverage Type handlers ───────────────────────────────────────────────────

pub async fn list_coverages(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let limit = params.limit.unwrap_or(50).min(200);
    let offset = (page - 1) * limit;

    let mut conds = vec!["1=1".to_string()];
    if let Some(cat) = &params.category {
        conds.push(format!("category = '{cat}'"));
    }
    if let Some(active) = &params.is_active {
        let b = active != "false";
        conds.push(format!("is_active = {b}"));
    }
    let where_sql = conds.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM commapp_coverage_types WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, CoverageTypeRow>(&format!(
        "SELECT id, code, name, description, category, section_ids, section_order,
                placeholder_map, is_standalone, requires_coverages, conflicts_with,
                icon, order_priority, is_active, created_at
         FROM commapp_coverage_types WHERE {where_sql}
         ORDER BY order_priority ASC LIMIT $1 OFFSET $2"
    ))
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let coverages: Vec<Value> = rows.iter().map(coverage_type_to_json).collect();
    Ok(Json(json!({ "coverages": coverages, "total": total, "page": page, "limit": limit })))
}

pub async fn get_coverage(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let c = fetch_coverage_type(&state, id).await?;
    Ok(Json(coverage_type_to_json(&c)))
}

pub async fn create_coverage(
    State(state): State<AppState>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let code = body["code"].as_str().ok_or_else(|| AppError::BadRequest("code is required".into()))?;
    let name = body["name"].as_str().ok_or_else(|| AppError::BadRequest("name is required".into()))?;
    let description = body["description"].as_str();
    let category = body["category"].as_str();
    let icon = body["icon"].as_str();
    let order_priority = body["order_priority"].as_i64().unwrap_or(100) as i32;
    let is_standalone = body["is_standalone"].as_bool().unwrap_or(false);

    let row = sqlx::query_as::<_, CoverageTypeRow>(
        "INSERT INTO commapp_coverage_types
             (code, name, description, category, icon, order_priority, is_standalone, is_active, created_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,TRUE,NOW())
         RETURNING id, code, name, description, category, section_ids, section_order,
                   placeholder_map, is_standalone, requires_coverages, conflicts_with,
                   icon, order_priority, is_active, created_at",
    )
    .bind(code)
    .bind(name)
    .bind(description)
    .bind(category)
    .bind(icon)
    .bind(order_priority)
    .bind(is_standalone)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(coverage_type_to_json(&row)))
}

pub async fn update_coverage(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_coverage_type(&state, id).await?;

    let name = body["name"].as_str().unwrap_or(&existing.name).to_string();
    let description = body["description"].as_str().map(String::from).or(existing.description);
    let category = body["category"].as_str().map(String::from).or(existing.category);
    let icon = body["icon"].as_str().map(String::from).or(existing.icon);
    let order_priority = body["order_priority"].as_i64().map(|v| v as i32).unwrap_or(existing.order_priority);
    let is_active = body["is_active"].as_bool().unwrap_or(existing.is_active);
    let is_standalone = body["is_standalone"].as_bool().unwrap_or(existing.is_standalone);

    let row = sqlx::query_as::<_, CoverageTypeRow>(
        "UPDATE commapp_coverage_types
         SET name=$1, description=$2, category=$3, icon=$4,
             order_priority=$5, is_active=$6, is_standalone=$7
         WHERE id=$8
         RETURNING id, code, name, description, category, section_ids, section_order,
                   placeholder_map, is_standalone, requires_coverages, conflicts_with,
                   icon, order_priority, is_active, created_at",
    )
    .bind(&name)
    .bind(description.as_deref())
    .bind(category.as_deref())
    .bind(icon.as_deref())
    .bind(order_priority)
    .bind(is_active)
    .bind(is_standalone)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(coverage_type_to_json(&row)))
}

pub async fn delete_coverage(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let _ = fetch_coverage_type(&state, id).await?;
    sqlx::query("UPDATE commapp_coverage_types SET is_active = FALSE WHERE id = $1")
        .bind(id).execute(&state.db).await.map_err(AppError::Database)?;
    Ok(Json(json!({ "message": "Coverage type deactivated successfully" })))
}

async fn fetch_coverage_type(state: &AppState, id: i32) -> ApiResult<CoverageTypeRow> {
    sqlx::query_as::<_, CoverageTypeRow>(
        "SELECT id, code, name, description, category, section_ids, section_order,
                placeholder_map, is_standalone, requires_coverages, conflicts_with,
                icon, order_priority, is_active, created_at
         FROM commapp_coverage_types WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

// ─── Application Type handlers ────────────────────────────────────────────────

pub async fn list_application_types(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let limit = params.limit.unwrap_or(50).min(200);
    let offset = (page - 1) * limit;

    let mut conds = vec!["1=1".to_string()];
    if let Some(active) = &params.is_active {
        let b = active != "false";
        conds.push(format!("is_active = {b}"));
    }
    let where_sql = conds.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM commapp_application_types WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, ApplicationTypeRow>(&format!(
        "SELECT id, code, name, description, template_id, enabled_components,
                required_components, optional_components, available_coverages,
                default_coverages, step_order, wizard_config, is_active, created_at, updated_at
         FROM commapp_application_types WHERE {where_sql}
         ORDER BY name ASC LIMIT $1 OFFSET $2"
    ))
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let app_types: Vec<Value> = rows.iter().map(app_type_to_json).collect();
    Ok(Json(json!({ "application_types": app_types, "total": total, "page": page, "limit": limit })))
}

pub async fn get_application_type(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let t = fetch_app_type_by_id(&state, id).await?;
    Ok(Json(app_type_to_json(&t)))
}

pub async fn get_application_type_by_code(
    State(state): State<AppState>,
    Path(code): Path<String>,
) -> ApiResult<Json<Value>> {
    let t = sqlx::query_as::<_, ApplicationTypeRow>(
        "SELECT id, code, name, description, template_id, enabled_components,
                required_components, optional_components, available_coverages,
                default_coverages, step_order, wizard_config, is_active, created_at, updated_at
         FROM commapp_application_types WHERE code = $1 AND is_active = TRUE",
    )
    .bind(&code)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    Ok(Json(app_type_to_json(&t)))
}

pub async fn create_application_type(
    State(state): State<AppState>,
    mut multipart_or_json: Multipart,
) -> ApiResult<Json<Value>> {
    // Try reading as multipart (may have optional file)
    let mut name: Option<String> = None;
    let mut code: Option<String> = None;
    let mut description: Option<String> = None;
    let mut enabled_components: Option<String> = None;
    let mut file_bytes: Option<Vec<u8>> = None;
    let mut file_name: Option<String> = None;

    while let Some(field) = multipart_or_json.next_field().await.map_err(|e| {
        AppError::BadRequest(format!("Multipart error: {e}"))
    })? {
        let fn_ = field.name().unwrap_or("").to_string();
        match fn_.as_str() {
            "name" => { name = Some(field.text().await.unwrap_or_default()); }
            "code" => { code = Some(field.text().await.unwrap_or_default()); }
            "description" => { description = Some(field.text().await.unwrap_or_default()); }
            "enabled_components" => { enabled_components = Some(field.text().await.unwrap_or_default()); }
            "template_file" => {
                file_name = field.file_name().map(String::from);
                file_bytes = Some(
                    field.bytes().await.map_err(|e| AppError::BadRequest(format!("{e}")))?.to_vec()
                );
            }
            _ => {}
        }
    }

    let name = name.ok_or_else(|| AppError::BadRequest("name is required".into()))?;
    let code = code.ok_or_else(|| AppError::BadRequest("code is required".into()))?;
    let components_json: Value = enabled_components
        .as_deref()
        .and_then(|s| serde_json::from_str(s).ok())
        .unwrap_or(json!([]));

    // Optionally handle template file upload
    let mut doc_template_id: Option<i32> = None;
    if let (Some(bytes), Some(fname)) = (file_bytes, file_name) {
        let stored_name = format!("{}.docx", Uuid::new_v4());
        let dir = PathBuf::from("instance/document_templates");
        let _ = fs::create_dir_all(&dir).await;
        let fpath = dir.join(&stored_name);
        let _ = fs::write(&fpath, &bytes).await;
        let fsize = bytes.len() as i32;

        let tid: i32 = sqlx::query_scalar(
            "INSERT INTO commapp_document_templates
                 (name, description, file_path, file_size, mime_type, category, is_active, version, placeholder_count, uploaded_at, updated_at)
             VALUES ($1,$2,$3,$4,'application/vnd.openxmlformats-officedocument.wordprocessingml.document','commercial_application',TRUE,1,0,NOW(),NOW())
             RETURNING id",
        )
        .bind(format!("{name} Template"))
        .bind(format!("Template for {name}"))
        .bind(fpath.to_string_lossy().as_ref())
        .bind(fsize)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

        doc_template_id = Some(tid);
    }

    let row = sqlx::query_as::<_, ApplicationTypeRow>(
        "INSERT INTO commapp_application_types
             (code, name, description, enabled_components, template_id, is_active, created_at, updated_at)
         VALUES ($1,$2,$3,$4,$5,TRUE,NOW(),NOW())
         RETURNING id, code, name, description, template_id, enabled_components,
                   required_components, optional_components, available_coverages,
                   default_coverages, step_order, wizard_config, is_active, created_at, updated_at",
    )
    .bind(&code)
    .bind(&name)
    .bind(description.as_deref())
    .bind(serde_json::to_string(&components_json).unwrap_or_else(|_| "[]".into()))
    .bind(doc_template_id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(app_type_to_json(&row)))
}

pub async fn update_application_type(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_app_type_by_id(&state, id).await?;

    let name = body["name"].as_str().unwrap_or(&existing.name).to_string();
    let description = body["description"].as_str().map(String::from).or(existing.description);
    let is_active = body["is_active"].as_bool().unwrap_or(existing.is_active);
    let enabled_components = body.get("enabled_components").cloned().or(existing.enabled_components);
    let required_components = body.get("required_components").cloned().or(existing.required_components);
    let optional_components = body.get("optional_components").cloned().or(existing.optional_components);
    let available_coverages = body.get("available_coverages").cloned().or(existing.available_coverages);
    let default_coverages = body.get("default_coverages").cloned().or(existing.default_coverages);
    let wizard_config = body.get("wizard_config").cloned().or(existing.wizard_config);

    let row = sqlx::query_as::<_, ApplicationTypeRow>(
        "UPDATE commapp_application_types
         SET name=$1, description=$2, is_active=$3, enabled_components=$4,
             required_components=$5, optional_components=$6, available_coverages=$7,
             default_coverages=$8, wizard_config=$9, updated_at=NOW()
         WHERE id=$10
         RETURNING id, code, name, description, template_id, enabled_components,
                   required_components, optional_components, available_coverages,
                   default_coverages, step_order, wizard_config, is_active, created_at, updated_at",
    )
    .bind(&name)
    .bind(description.as_deref())
    .bind(is_active)
    .bind(enabled_components.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "[]".into())).as_deref())
    .bind(required_components.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "[]".into())).as_deref())
    .bind(optional_components.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "[]".into())).as_deref())
    .bind(available_coverages.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "[]".into())).as_deref())
    .bind(default_coverages.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "[]".into())).as_deref())
    .bind(wizard_config.as_ref().map(|v| serde_json::to_string(v).unwrap_or_else(|_| "null".into())).as_deref())
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(app_type_to_json(&row)))
}

pub async fn delete_application_type(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let _ = fetch_app_type_by_id(&state, id).await?;
    sqlx::query("UPDATE commapp_application_types SET is_active = FALSE WHERE id = $1")
        .bind(id).execute(&state.db).await.map_err(AppError::Database)?;
    Ok(Json(json!({ "message": "Application type deactivated successfully" })))
}

pub async fn get_placeholder_reference(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let t = fetch_app_type_by_id(&state, id).await?;

    let wizard_config = t.wizard_config.clone().unwrap_or(json!({}));
    let steps = wizard_config["steps"].as_array().cloned().unwrap_or_default();

    let mut section_ids: Vec<i64> = vec![];
    for step in &steps {
        if let Some(comps) = step["components"].as_array() {
            for c in comps {
                if let Some(sid) = c.as_i64() {
                    if !section_ids.contains(&sid) { section_ids.push(sid); }
                }
            }
        }
    }

    let mut sections_data = vec![];
    for sid in &section_ids {
        let comp_opt = sqlx::query_as::<_, FormComponentRow>(
            "SELECT id, code, name, description, section_type, vue_component_name,
                    field_schema, placeholder_map, usage_count, used_in_components,
                    icon, default_props, is_active, created_at, updated_at
             FROM commapp_form_components WHERE id = $1",
        )
        .bind(*sid as i32)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?;

        if let Some(comp) = comp_opt {
            sections_data.push(json!({
                "id": comp.id,
                "code": comp.code,
                "name": comp.name,
                "field_schema": comp.field_schema.clone().unwrap_or(json!({})),
                "section_type": comp.section_type,
            }));
        }
    }

    Ok(Json(json!({
        "application_type_id": id,
        "code": t.code,
        "name": t.name,
        "sections": sections_data,
        "note": "Use the Flask endpoint /api/template-management/application-types/{id}/placeholder-reference to download a Word document placeholder reference.",
    })))
}

async fn fetch_app_type_by_id(state: &AppState, id: i32) -> ApiResult<ApplicationTypeRow> {
    sqlx::query_as::<_, ApplicationTypeRow>(
        "SELECT id, code, name, description, template_id, enabled_components,
                required_components, optional_components, available_coverages,
                default_coverages, step_order, wizard_config, is_active, created_at, updated_at
         FROM commapp_application_types WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

// ─── Validation utilities ─────────────────────────────────────────────────────

pub async fn validate_section_data(
    State(state): State<AppState>,
    Path(code): Path<String>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let comp_opt = sqlx::query_as::<_, FormComponentRow>(
        "SELECT id, code, name, description, section_type, vue_component_name,
                field_schema, placeholder_map, usage_count, used_in_components,
                icon, default_props, is_active, created_at, updated_at
         FROM commapp_form_components WHERE code = $1",
    )
    .bind(&code)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let field_schema = comp_opt.field_schema.clone().unwrap_or(json!({}));
    let fields = field_schema["fields"].as_array().cloned().unwrap_or_default();

    let mut errors: Vec<Value> = vec![];
    for field in &fields {
        let field_name = field["name"].as_str().unwrap_or("");
        let is_required = field["required"].as_bool().unwrap_or(false);
        if is_required {
            let val = body.get(field_name);
            if val.is_none() || val == Some(&json!(null)) || val == Some(&json!("")) {
                errors.push(json!({ "field": field_name, "message": "This field is required" }));
            }
        }
    }

    Ok(Json(json!({
        "is_valid": errors.is_empty(),
        "errors": errors,
        "section_code": code,
        "section_name": comp_opt.name,
    })))
}

pub async fn validate_application_data(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<Value>,
) -> ApiResult<Json<Value>> {
    let app_type = fetch_app_type_by_id(&state, id).await?;
    let enabled_components = app_type.enabled_components.clone().unwrap_or(json!([]));
    let component_ids: Vec<i64> = enabled_components
        .as_array()
        .map(|a| a.iter().filter_map(|v| v.as_i64()).collect())
        .unwrap_or_default();

    let mut errors_by_section: std::collections::HashMap<String, Vec<Value>> = std::collections::HashMap::new();
    let mut all_valid = true;

    for cid in &component_ids {
        let comp_opt = sqlx::query_as::<_, FormComponentRow>(
            "SELECT id, code, name, description, section_type, vue_component_name,
                    field_schema, placeholder_map, usage_count, used_in_components,
                    icon, default_props, is_active, created_at, updated_at
             FROM commapp_form_components WHERE id = $1",
        )
        .bind(*cid as i32)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?;

        if let Some(comp) = comp_opt {
            let field_schema = comp.field_schema.clone().unwrap_or(json!({}));
            let fields = field_schema["fields"].as_array().cloned().unwrap_or_default();
            let section_data = body.get(&comp.code).cloned().unwrap_or(json!({}));
            let mut errs = vec![];

            for field in &fields {
                let field_name = field["name"].as_str().unwrap_or("");
                let is_required = field["required"].as_bool().unwrap_or(false);
                if is_required {
                    let val = section_data.get(field_name);
                    if val.is_none() || val == Some(&json!(null)) || val == Some(&json!("")) {
                        errs.push(json!({ "field": field_name, "message": "This field is required" }));
                    }
                }
            }

            if !errs.is_empty() {
                all_valid = false;
                errors_by_section.insert(comp.code.clone(), errs);
            }
        }
    }

    Ok(Json(json!({
        "is_valid": all_valid,
        "errors_by_section": errors_by_section,
        "application_type_id": id,
    })))
}

pub async fn get_section_schema(
    State(state): State<AppState>,
    Path(code): Path<String>,
) -> ApiResult<Json<Value>> {
    let comp = sqlx::query_as::<_, FormComponentRow>(
        "SELECT id, code, name, description, section_type, vue_component_name,
                field_schema, placeholder_map, usage_count, used_in_components,
                icon, default_props, is_active, created_at, updated_at
         FROM commapp_form_components WHERE code = $1",
    )
    .bind(&code)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    Ok(Json(json!({
        "code": comp.code,
        "name": comp.name,
        "section_type": comp.section_type,
        "field_schema": comp.field_schema.clone().unwrap_or(json!({})),
        "placeholder_map": comp.placeholder_map.clone().unwrap_or(json!({})),
        "description": comp.description,
    })))
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

/// Minimal placeholder extractor for .docx (ZIP + XML text scan).
fn extract_placeholders_simple(bytes: &[u8]) -> Vec<String> {
    use std::io::Read;
    let cursor = std::io::Cursor::new(bytes);
    let mut archive = match zip::ZipArchive::new(cursor) {
        Ok(a) => a,
        Err(_) => return vec![],
    };

    let mut text = String::new();
    for i in 0..archive.len() {
        if let Ok(mut file) = archive.by_index(i) {
            if file.name().ends_with(".xml") {
                let _ = file.read_to_string(&mut text);
            }
        }
    }

    let re = match regex::Regex::new(r"\{\{([^}]+)\}\}") {
        Ok(r) => r,
        Err(_) => return vec![],
    };

    let mut vars: Vec<String> = re
        .captures_iter(&text)
        .filter_map(|c| c.get(0))
        .map(|m| m.as_str().to_string())
        .collect::<std::collections::HashSet<String>>()
        .into_iter()
        .collect();
    vars.sort();
    vars
}
