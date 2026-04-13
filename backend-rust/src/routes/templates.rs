use axum::{
    Json, Router,
    body::Body,
    extract::{Multipart, Path, Query, State},
    http::{StatusCode, header},
    response::Response,
    routing::{delete, get, post, put},
};
use chrono::NaiveDateTime;
use rust_decimal::Decimal;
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

/// Available DB tables for field-mapping picker (static list)
const AVAILABLE_TABLES: &[(&str, &str)] = &[
    ("client", "Client"),
    ("policy", "Policy"),
    ("policy_event", "Policy Event"),
    ("insurance_company", "Insurance Company"),
    ("policy_type", "Line of Business"),
    ("users", "User / Agent"),
    ("brokerage", "Brokerage"),
    ("branch", "Branch"),
];

const TABLE_FIELDS: &[(&str, &[(&str, &str)])] = &[
    ("client", &[
        ("customer_code", "Customer Code"),
        ("name", "Full Name"),
        ("first_name", "First Name"),
        ("last_name", "Last Name"),
        ("email", "Email"),
        ("phone", "Phone"),
        ("address", "Address"),
        ("city", "City"),
        ("province", "Province"),
        ("postal_code", "Postal Code"),
    ]),
    ("policy", &[
        ("policy_number", "Policy Number"),
        ("start_date", "Start Date"),
        ("expiry_date", "Expiry Date"),
        ("premium", "Premium"),
        ("latest_premium", "Latest Premium"),
        ("commission_rate", "Commission Rate"),
        ("is_renewal", "Is Renewal"),
    ]),
    ("policy_event", &[
        ("transaction_type", "Transaction Type"),
        ("statement_month", "Statement Month"),
        ("premium", "Premium"),
        ("actual_commission", "Actual Commission"),
    ]),
    ("insurance_company", &[
        ("name", "Company Name"),
        ("code", "Company Code"),
        ("contact_name", "Contact Name"),
        ("phone", "Phone"),
        ("email", "Email"),
    ]),
    ("policy_type", &[
        ("name", "LOB Name"),
        ("code", "LOB Code"),
        ("business_segment", "Business Segment"),
    ]),
    ("users", &[
        ("email", "Agent Email"),
        ("first_name", "Agent First Name"),
        ("last_name", "Agent Last Name"),
        ("license_number", "License Number"),
        ("license_province", "License Province"),
    ]),
];

pub fn router() -> Router<AppState> {
    Router::new()
        // Static template-fields routes
        .route(
            "/api/template-fields/available-tables",
            get(list_available_tables),
        )
        .route(
            "/api/template-fields/table/{name}/fields",
            get(list_table_fields),
        )
        // Document templates — upload BEFORE /{id} to avoid matching
        .route(
            "/api/document-templates",
            get(list_templates),
        )
        .route(
            "/api/document-templates/upload",
            post(upload_template),
        )
        .route(
            "/api/document-templates/{id}",
            get(get_template).put(update_template).delete(delete_template),
        )
        .route(
            "/api/document-templates/{id}/field-mappings",
            post(update_field_mappings),
        )
        .route(
            "/api/document-templates/{id}/generate",
            post(generate_document),
        )
        .route(
            "/api/document-templates/{id}/generations",
            get(list_generations),
        )
}

// ─── Row types ─────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct TemplateRow {
    id: i32,
    name: String,
    description: Option<String>,
    category: Option<String>,
    template_filename: String,
    template_path: String,
    file_size: Option<i32>,
    uploaded_at: Option<NaiveDateTime>,
    uploaded_by: Option<String>,
    is_active: bool,
    requires_policy: bool,
    show_coverages: bool,
    show_certificate_holder: bool,
    show_named_insured: bool,
    default_filename_pattern: Option<String>,
    field_mappings: String,
    custom_fields: Option<String>,
    version: i32,
    created_at: Option<NaiveDateTime>,
    updated_at: Option<NaiveDateTime>,
}

#[derive(Debug, sqlx::FromRow)]
struct GenerationLogRow {
    id: i32,
    template_id: i32,
    document_id: Option<i32>,
    client_customer_code: Option<String>,
    policy_id: Option<i32>,
    generated_by: Option<String>,
    generated_at: NaiveDateTime,
    success: bool,
    error_message: Option<String>,
}

fn template_to_json(t: &TemplateRow, generation_count: i64, last_generated: Option<&NaiveDateTime>) -> Value {
    let field_mappings: Value = serde_json::from_str(&t.field_mappings).unwrap_or(json!({}));
    let field_count = field_mappings
        .get("database_fields")
        .and_then(|v| v.as_array())
        .map(|a| a.len())
        .unwrap_or(0);
    let extracted_vars = field_mappings
        .get("extracted_variables")
        .cloned()
        .unwrap_or(json!([]));

    json!({
        "id": t.id,
        "name": t.name,
        "description": t.description,
        "category": t.category,
        "template_filename": t.template_filename,
        "template_path": t.template_path,
        "file_size": t.file_size,
        "uploaded_at": t.uploaded_at,
        "uploaded_by": t.uploaded_by,
        "is_active": t.is_active,
        "requires_policy": t.requires_policy,
        "show_coverages": t.show_coverages,
        "show_certificate_holder": t.show_certificate_holder,
        "show_named_insured": t.show_named_insured,
        "default_filename_pattern": t.default_filename_pattern,
        "field_mappings": field_mappings,
        "custom_fields": t.custom_fields.as_ref().and_then(|s| serde_json::from_str::<Value>(s).ok()),
        "version": t.version,
        "field_count": field_count,
        "extracted_variables": extracted_vars,
        "generation_count": generation_count,
        "last_generated_at": last_generated,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
    })
}

// ─── Params ───────────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct TemplateListParams {
    pub category: Option<String>,
    pub is_active: Option<String>,
    pub search: Option<String>,
    pub page: Option<i64>,
    pub per_page: Option<i64>,
}

#[derive(Debug, Deserialize)]
pub struct GenerationsParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
}

#[derive(Debug, Deserialize)]
pub struct UpdateTemplateBody {
    pub name: Option<String>,
    pub description: Option<String>,
    pub category: Option<String>,
    pub is_active: Option<bool>,
    pub requires_policy: Option<bool>,
    pub show_coverages: Option<bool>,
    pub show_certificate_holder: Option<bool>,
    pub show_named_insured: Option<bool>,
    pub default_filename_pattern: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct FieldMappingsBody {
    pub database_fields: Option<Vec<Value>>,
    pub custom_fields: Option<Vec<Value>>,
}

#[derive(Debug, Deserialize)]
pub struct GenerateBody {
    pub client_code: Option<String>,
    pub policy_id: Option<i32>,
    pub custom_values: Option<Value>,
    pub certificate_holder: Option<Value>,
    pub named_insured: Option<Value>,
    pub activity_params: Option<Value>,
}

// ─── Static field tables ──────────────────────────────────────────────────────

pub async fn list_available_tables() -> Json<Value> {
    let tables: Vec<Value> = AVAILABLE_TABLES
        .iter()
        .map(|(key, label)| json!({"key": key, "label": label}))
        .collect();
    Json(json!({ "tables": tables }))
}

pub async fn list_table_fields(
    Path(name): Path<String>,
) -> ApiResult<Json<Value>> {
    let fields_opt = TABLE_FIELDS
        .iter()
        .find(|(table, _)| *table == name.as_str());

    match fields_opt {
        Some((_, fields)) => {
            let f: Vec<Value> = fields
                .iter()
                .map(|(col, label)| json!({"column": col, "label": label}))
                .collect();
            Ok(Json(json!({ "table": name, "fields": f })))
        }
        None => Err(AppError::NotFound),
    }
}

// ─── Template CRUD ─────────────────────────────────────────────────────────────

pub async fn list_templates(
    State(state): State<AppState>,
    Query(params): Query<TemplateListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(25).min(100);
    let offset = (page - 1) * per_page;

    let mut conditions = vec!["1=1".to_string()];
    if let Some(cat) = &params.category {
        conditions.push(format!("dt.category = '{cat}'"));
    }
    if let Some(active) = &params.is_active {
        let b = active != "false";
        conditions.push(format!("dt.is_active = {b}"));
    }
    let where_sql = conditions.join(" AND ");
    let search_filter = params
        .search
        .as_ref()
        .map(|s| format!(" AND (dt.name ILIKE '%{s}%' OR dt.description ILIKE '%{s}%')"))
        .unwrap_or_default();

    let count_sql = format!(
        "SELECT COUNT(*) FROM document_templates dt WHERE {where_sql}{search_filter}"
    );
    let total: i64 = sqlx::query_scalar(&count_sql)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let sql = format!(
        "SELECT id, name, description, category, template_filename, template_path,
                file_size, uploaded_at, uploaded_by, is_active, requires_policy,
                show_coverages, show_certificate_holder, show_named_insured,
                default_filename_pattern, field_mappings, custom_fields, version,
                created_at, updated_at
         FROM document_templates dt
         WHERE {where_sql}{search_filter}
         ORDER BY name ASC
         LIMIT $1 OFFSET $2"
    );

    let rows = sqlx::query_as::<_, TemplateRow>(&sql)
        .bind(per_page)
        .bind(offset)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let template_ids: Vec<i32> = rows.iter().map(|r| r.id).collect();
    let mut gen_counts: std::collections::HashMap<i32, i64> = std::collections::HashMap::new();
    let mut last_gen: std::collections::HashMap<i32, NaiveDateTime> = std::collections::HashMap::new();

    if !template_ids.is_empty() {
        #[derive(Debug, sqlx::FromRow)]
        struct GenStats { template_id: i32, cnt: i64, last_at: Option<NaiveDateTime> }
        let gen_rows = sqlx::query_as::<_, GenStats>(
            "SELECT template_id, COUNT(*) AS cnt, MAX(generated_at) AS last_at
             FROM document_generation_log
             WHERE success = TRUE AND template_id = ANY($1)
             GROUP BY template_id",
        )
        .bind(&template_ids)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

        for g in gen_rows {
            gen_counts.insert(g.template_id, g.cnt);
            if let Some(la) = g.last_at { last_gen.insert(g.template_id, la); }
        }
    }

    let templates: Vec<Value> = rows
        .iter()
        .map(|t| {
            let cnt = gen_counts.get(&t.id).copied().unwrap_or(0);
            template_to_json(t, cnt, last_gen.get(&t.id))
        })
        .collect();

    Ok(Json(json!({
        "data": templates,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": (total + per_page - 1) / per_page,
    })))
}

pub async fn get_template(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let t = fetch_template_row(&state, id).await?;
    let cnt: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM document_generation_log WHERE template_id = $1 AND success = TRUE",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    #[derive(sqlx::FromRow)]
    struct LastGen { generated_at: NaiveDateTime }
    let last = sqlx::query_as::<_, LastGen>(
        "SELECT generated_at FROM document_generation_log
         WHERE template_id = $1 AND success = TRUE
         ORDER BY generated_at DESC LIMIT 1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(template_to_json(&t, cnt, last.as_ref().map(|l| &l.generated_at))))
}

async fn fetch_template_row(state: &AppState, id: i32) -> ApiResult<TemplateRow> {
    sqlx::query_as::<_, TemplateRow>(
        "SELECT id, name, description, category, template_filename, template_path,
                file_size, uploaded_at, uploaded_by, is_active, requires_policy,
                show_coverages, show_certificate_holder, show_named_insured,
                default_filename_pattern, field_mappings, custom_fields, version,
                created_at, updated_at
         FROM document_templates WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

pub async fn upload_template(
    State(state): State<AppState>,
    current_user: CurrentUser,
    mut multipart: Multipart,
) -> ApiResult<Json<Value>> {
    let mut file_bytes: Option<Vec<u8>> = None;
    let mut original_filename: Option<String> = None;
    let mut name: Option<String> = None;
    let mut description: Option<String> = None;
    let mut category: Option<String> = None;
    let mut requires_policy = false;

    while let Some(field) = multipart.next_field().await.map_err(|e| {
        AppError::BadRequest(format!("Multipart error: {e}"))
    })? {
        let field_name = field.name().unwrap_or("").to_string();
        match field_name.as_str() {
            "file" => {
                original_filename = field.file_name().map(String::from);
                file_bytes = Some(
                    field.bytes().await.map_err(|e| AppError::BadRequest(format!("File read error: {e}")))?.to_vec()
                );
            }
            "name" => { name = Some(field.text().await.unwrap_or_default()); }
            "description" => { description = Some(field.text().await.unwrap_or_default()); }
            "category" => { category = Some(field.text().await.unwrap_or_default()); }
            "requires_policy" => {
                let v = field.text().await.unwrap_or_default();
                requires_policy = v == "true";
            }
            _ => {}
        }
    }

    let file_bytes = file_bytes.ok_or_else(|| AppError::BadRequest("No file provided".into()))?;
    let original_filename = original_filename.ok_or_else(|| AppError::BadRequest("No filename".into()))?;
    let template_name = name.ok_or_else(|| AppError::BadRequest("Template name is required".into()))?;

    let ext = std::path::Path::new(&original_filename)
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();
    if ext != "docx" {
        return Err(AppError::BadRequest("Only .docx files are supported".into()));
    }

    // Extract {{placeholders}} from the docx (simple text scan of XML content)
    let extracted_vars = extract_placeholders_from_docx(&file_bytes);

    // Save file
    let base_dir = get_template_base_dir(&state).await;
    let dir = PathBuf::from(&base_dir).join("document_templates");
    fs::create_dir_all(&dir).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Failed to create dir: {e}"))
    })?;

    let stored_filename = format!("{}.docx", Uuid::new_v4());
    let file_path = dir.join(&stored_filename);
    let relative_path = format!("document_templates/{stored_filename}");
    let file_size = file_bytes.len() as i32;

    fs::write(&file_path, &file_bytes).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Failed to write template: {e}"))
    })?;

    let initial_mappings = json!({
        "database_fields": [],
        "custom_fields": [],
        "extracted_variables": extracted_vars,
    });
    let field_mappings_str = serde_json::to_string(&initial_mappings).unwrap_or_else(|_| "{}".into());

    let row = sqlx::query_as::<_, TemplateRow>(
        "INSERT INTO document_templates
             (name, description, category, template_filename, template_path, file_size,
              uploaded_at, uploaded_by, is_active, requires_policy, field_mappings,
              show_coverages, show_certificate_holder, show_named_insured, version, created_at, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, NOW(), $7, TRUE, $8, $9, FALSE, FALSE, FALSE, 1, NOW(), NOW())
         RETURNING id, name, description, category, template_filename, template_path,
                   file_size, uploaded_at, uploaded_by, is_active, requires_policy,
                   show_coverages, show_certificate_holder, show_named_insured,
                   default_filename_pattern, field_mappings, custom_fields, version,
                   created_at, updated_at",
    )
    .bind(&template_name)
    .bind(&description)
    .bind(category.as_deref().unwrap_or("general"))
    .bind(&original_filename)
    .bind(&relative_path)
    .bind(file_size)
    .bind(&current_user.email)
    .bind(requires_policy)
    .bind(&field_mappings_str)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(template_to_json(&row, 0, None)))
}

pub async fn update_template(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateTemplateBody>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_template_row(&state, id).await?;

    let name = body.name.unwrap_or(existing.name);
    let description = body.description.or(existing.description);
    let category = body.category.or(existing.category);
    let is_active = body.is_active.unwrap_or(existing.is_active);
    let requires_policy = body.requires_policy.unwrap_or(existing.requires_policy);
    let show_coverages = body.show_coverages.unwrap_or(existing.show_coverages);
    let show_cert_holder = body.show_certificate_holder.unwrap_or(existing.show_certificate_holder);
    let show_named_insured = body.show_named_insured.unwrap_or(existing.show_named_insured);
    let default_pattern = body.default_filename_pattern.or(existing.default_filename_pattern);

    let row = sqlx::query_as::<_, TemplateRow>(
        "UPDATE document_templates
         SET name=$1, description=$2, category=$3, is_active=$4, requires_policy=$5,
             show_coverages=$6, show_certificate_holder=$7, show_named_insured=$8,
             default_filename_pattern=$9, updated_at=NOW()
         WHERE id=$10
         RETURNING id, name, description, category, template_filename, template_path,
                   file_size, uploaded_at, uploaded_by, is_active, requires_policy,
                   show_coverages, show_certificate_holder, show_named_insured,
                   default_filename_pattern, field_mappings, custom_fields, version,
                   created_at, updated_at",
    )
    .bind(&name)
    .bind(description.as_deref())
    .bind(category.as_deref())
    .bind(is_active)
    .bind(requires_policy)
    .bind(show_coverages)
    .bind(show_cert_holder)
    .bind(show_named_insured)
    .bind(default_pattern.as_deref())
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let cnt: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM document_generation_log WHERE template_id = $1 AND success = TRUE",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(template_to_json(&row, cnt, None)))
}

pub async fn delete_template(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    let row = fetch_template_row(&state, id).await?;

    // Delete physical file
    let base_dir = get_template_base_dir(&state).await;
    let full_path = PathBuf::from(&base_dir).join(&row.template_path);
    let _ = fs::remove_file(&full_path).await;

    sqlx::query("DELETE FROM document_templates WHERE id = $1")
        .bind(id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({"success": true, "message": "Template deleted"})))
}

pub async fn update_field_mappings(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<FieldMappingsBody>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_template_row(&state, id).await?;

    let mut mappings: Value = serde_json::from_str(&existing.field_mappings).unwrap_or(json!({}));

    if let Some(db_fields) = body.database_fields {
        mappings["database_fields"] = json!(db_fields);
    }
    if let Some(custom) = body.custom_fields {
        mappings["custom_fields"] = json!(custom);
    }

    let mappings_str = serde_json::to_string(&mappings)
        .map_err(|e| AppError::Internal(anyhow::anyhow!("JSON serialize error: {e}")))?;

    sqlx::query(
        "UPDATE document_templates SET field_mappings = $1, updated_at = NOW() WHERE id = $2",
    )
    .bind(&mappings_str)
    .bind(id)
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": true,
        "template_id": id,
        "field_mappings": mappings,
    })))
}

pub async fn generate_document(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<GenerateBody>,
) -> ApiResult<Json<Value>> {
    let tmpl = fetch_template_row(&state, id).await?;

    // Log the generation attempt
    // Actual Word generation requires docx manipulation — delegate to Flask or mark as pending
    // For now, record the attempt and return the template metadata with a note.
    // In production, this would either call a generation microservice or use a Rust docx crate.
    let log_id = sqlx::query_scalar::<_, i32>(
        "INSERT INTO document_generation_log
             (template_id, client_customer_code, policy_id, generated_by,
              generated_at, success, field_values_snapshot)
         VALUES ($1, $2, $3, $4, NOW(), FALSE, $5)
         RETURNING id",
    )
    .bind(id)
    .bind(body.client_code.as_deref())
    .bind(body.policy_id)
    .bind(&current_user.email)
    .bind(serde_json::to_string(&body.custom_values.unwrap_or(json!({}))).ok().as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({
        "success": false,
        "message": "Document generation requires the Python service. Please use the Flask endpoint for generation.",
        "template_id": id,
        "template_name": tmpl.name,
        "log_id": log_id,
    })))
}

pub async fn list_generations(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Query(params): Query<GenerationsParams>,
) -> ApiResult<Json<Value>> {
    // Verify template exists
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM document_templates WHERE id = $1)")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(25).min(100);
    let offset = (page - 1) * per_page;

    let total: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM document_generation_log WHERE template_id = $1",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, GenerationLogRow>(
        "SELECT id, template_id, document_id, client_customer_code, policy_id,
                generated_by, generated_at, success, error_message
         FROM document_generation_log
         WHERE template_id = $1
         ORDER BY generated_at DESC
         LIMIT $2 OFFSET $3",
    )
    .bind(id)
    .bind(per_page)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let logs: Vec<Value> = rows
        .iter()
        .map(|r| {
            json!({
                "id": r.id,
                "template_id": r.template_id,
                "document_id": r.document_id,
                "client_customer_code": r.client_customer_code,
                "policy_id": r.policy_id,
                "generated_by": r.generated_by,
                "generated_at": r.generated_at,
                "success": r.success,
                "error_message": r.error_message,
            })
        })
        .collect();

    Ok(Json(json!({
        "generations": logs,
        "total": total,
        "page": page,
        "per_page": per_page,
    })))
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

async fn get_template_base_dir(state: &AppState) -> String {
    sqlx::query_scalar::<_, String>(
        "SELECT value FROM system_settings WHERE key = 'documents_base_dir' LIMIT 1",
    )
    .fetch_optional(&state.db)
    .await
    .ok()
    .flatten()
    .unwrap_or_else(|| "instance".to_string())
}

/// Extract {{variable}} placeholders from a .docx file (ZIP + XML content scan).
fn extract_placeholders_from_docx(bytes: &[u8]) -> Vec<String> {
    use std::io::Read;
    let cursor = std::io::Cursor::new(bytes);
    let mut archive = match zip::ZipArchive::new(cursor) {
        Ok(a) => a,
        Err(_) => return vec![],
    };

    let mut text = String::new();
    for i in 0..archive.len() {
        if let Ok(mut file) = archive.by_index(i) {
            let name = file.name().to_string();
            if name.ends_with(".xml") {
                let _ = file.read_to_string(&mut text);
            }
        }
    }

    // Find all {{placeholder}} patterns
    let re = regex::Regex::new(r"\{\{([^}]+)\}\}").unwrap_or_else(|_| {
        regex::Regex::new(r"\{\{").unwrap()
    });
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
