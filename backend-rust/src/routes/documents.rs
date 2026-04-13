use axum::{
    Json, Router,
    body::Body,
    extract::{Multipart, Path, Query, State},
    http::{HeaderMap, HeaderValue, StatusCode, header},
    response::Response,
    routing::{delete, get, post, put},
};
use chrono::{NaiveDate, NaiveDateTime};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::path::PathBuf;
use tokio::fs;
use uuid::Uuid;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

const ALLOWED_EXTENSIONS: &[&str] = &[
    "pdf", "docx", "doc", "xlsx", "xls", "jpg", "jpeg", "png", "gif", "tiff", "tif", "txt",
    "csv",
];

pub fn router() -> Router<AppState> {
    Router::new()
        // Document categories — static reorder before /{id}
        .route(
            "/api/document-categories",
            get(list_categories).post(create_category),
        )
        .route(
            "/api/document-categories/reorder",
            post(reorder_categories),
        )
        .route(
            "/api/document-categories/{id}",
            put(update_category_handler).delete(delete_category),
        )
        .route(
            "/api/document-categories/{id}/toggle-active",
            post(toggle_category_active),
        )
        // Client documents
        .route(
            "/api/clients/{code}/documents",
            get(list_client_documents).post(upload_client_document),
        )
        // General documents list
        .route("/api/documents", get(list_documents))
        // Per-document routes — static before dynamic
        .route("/api/documents/{id}/view", get(view_document))
        .route("/api/documents/{id}/download", get(download_document))
        .route("/api/documents/{id}/reassign", post(reassign_document))
        .route(
            "/api/documents/{id}",
            get(get_document).put(update_document).delete(delete_document),
        )
        // Business documents
        .route(
            "/api/business/documents",
            get(list_business_documents).post(upload_business_document),
        )
        .route("/api/business/tax-summary", get(get_tax_summary))
        .route("/api/business/tax-export-data", get(get_tax_export_data))
}

// ─── Row types ────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow, Serialize)]
struct CategoryRow {
    id: i32,
    name: String,
    description: Option<String>,
    category_type: String,
    requires_policy: bool,
    sort_order: i32,
    is_active: bool,
    document_count: Option<i64>,
    created_at: Option<NaiveDate>,
    updated_at: Option<NaiveDate>,
}

fn category_to_json(c: &CategoryRow) -> Value {
    json!({
        "id": c.id,
        "name": c.name,
        "description": c.description,
        "category_type": c.category_type,
        "requires_policy": c.requires_policy,
        "sort_order": c.sort_order,
        "is_active": c.is_active,
        "document_count": c.document_count.unwrap_or(0),
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    })
}

#[derive(Debug, sqlx::FromRow)]
struct DocumentRow {
    id: i32,
    client_customer_code: Option<String>,
    policy_id: Option<i32>,
    document_type: String,
    document_category_id: i32,
    category_name: Option<String>,
    filename: String,
    stored_filename: String,
    file_path: String,
    file_size: Option<i32>,
    mime_type: Option<String>,
    uploaded_by: Option<String>,
    uploaded_at: Option<NaiveDate>,
    notes: Option<String>,
    user_id: Option<i32>,
    tax_category_id: Option<i32>,
    expense_date: Option<NaiveDate>,
    expense_amount: Option<Decimal>,
}

fn doc_to_json(d: &DocumentRow) -> Value {
    json!({
        "id": d.id,
        "document_type": d.document_type,
        "document_category_id": d.document_category_id,
        "category_name": d.category_name,
        "filename": d.filename,
        "stored_filename": d.stored_filename,
        "file_path": d.file_path,
        "file_size": d.file_size,
        "mime_type": d.mime_type,
        "uploaded_by": d.uploaded_by,
        "uploaded_at": d.uploaded_at,
        "notes": d.notes,
        "client_customer_code": d.client_customer_code,
        "policy_id": d.policy_id,
        "user_id": d.user_id,
        "tax_category_id": d.tax_category_id,
        "expense_date": d.expense_date,
        "expense_amount": d.expense_amount,
    })
}

// ─── Params ───────────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct CategoryListParams {
    pub active_only: Option<String>,
    pub category_type: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct CreateCategoryBody {
    pub name: String,
    pub description: Option<String>,
    pub category_type: Option<String>,
    pub requires_policy: Option<bool>,
    pub sort_order: Option<i32>,
    pub is_active: Option<bool>,
}

#[derive(Debug, Deserialize)]
pub struct UpdateCategoryBody {
    pub name: Option<String>,
    pub description: Option<String>,
    pub category_type: Option<String>,
    pub requires_policy: Option<bool>,
    pub sort_order: Option<i32>,
    pub is_active: Option<bool>,
}

#[derive(Debug, Deserialize)]
pub struct ReorderItem {
    pub id: i32,
    pub sort_order: i32,
}

#[derive(Debug, Deserialize)]
pub struct ReorderBody {
    pub categories: Vec<ReorderItem>,
}

#[derive(Debug, Deserialize)]
pub struct DocListParams {
    pub page: Option<i64>,
    pub per_page: Option<i64>,
    pub sort: Option<String>,
    pub order: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct ClientDocListParams {
    pub category_id: Option<i32>,
    pub policy_id: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct UpdateDocBody {
    pub document_category_id: Option<i32>,
    pub notes: Option<String>,
    pub policy_id: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct ReassignBody {
    pub policy_id: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct BusinessDocListParams {
    pub tax_year: Option<i32>,
    pub tax_category_id: Option<i32>,
    pub page: Option<i64>,
    pub per_page: Option<i64>,
}

#[derive(Debug, Deserialize)]
pub struct TaxQueryParams {
    pub tax_year: i32,
}

// ─── Document Categories ──────────────────────────────────────────────────────

pub async fn list_categories(
    State(state): State<AppState>,
    Query(params): Query<CategoryListParams>,
) -> ApiResult<Json<Value>> {
    let active_only = params
        .active_only
        .as_deref()
        .map(|v| v != "false")
        .unwrap_or(false);

    let mut conditions = vec!["1=1".to_string()];
    if active_only {
        conditions.push("dc.is_active = TRUE".to_string());
    }
    if let Some(ct) = &params.category_type {
        conditions.push(format!("dc.category_type = '{ct}'"));
    }
    let where_clause = conditions.join(" AND ");

    let sql = format!(
        "SELECT dc.id, dc.name, dc.description, dc.category_type,
                dc.requires_policy, dc.sort_order, dc.is_active,
                dc.created_at, dc.updated_at,
                COUNT(d.id) AS document_count
         FROM document_categories dc
         LEFT JOIN documents d ON d.document_category_id = dc.id
         WHERE {where_clause}
         GROUP BY dc.id
         ORDER BY dc.sort_order ASC, dc.name ASC"
    );

    let rows = sqlx::query_as::<_, CategoryRow>(&sql)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let categories: Vec<Value> = rows.iter().map(category_to_json).collect();
    Ok(Json(json!({ "categories": categories })))
}

pub async fn create_category(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Json(body): Json<CreateCategoryBody>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    let row = sqlx::query_as::<_, CategoryRow>(
        "INSERT INTO document_categories
             (name, description, category_type, requires_policy, sort_order, is_active, created_at, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, CURRENT_DATE, CURRENT_DATE)
         RETURNING id, name, description, category_type, requires_policy, sort_order, is_active,
                   created_at, updated_at, 0::bigint AS document_count",
    )
    .bind(&body.name)
    .bind(&body.description)
    .bind(body.category_type.as_deref().unwrap_or("client_document"))
    .bind(body.requires_policy.unwrap_or(false))
    .bind(body.sort_order.unwrap_or(0))
    .bind(body.is_active.unwrap_or(true))
    .fetch_one(&state.db)
    .await
    .map_err(|e| {
        if e.to_string().contains("unique") || e.to_string().contains("duplicate") {
            AppError::Conflict(format!("Category '{}' already exists", body.name))
        } else {
            AppError::Database(e)
        }
    })?;

    Ok(Json(category_to_json(&row)))
}

// Shared implementation
async fn update_category_impl(
    state: &AppState,
    id: i32,
    body: UpdateCategoryBody,
) -> ApiResult<Value> {
    let existing = sqlx::query_as::<_, CategoryRow>(
        "SELECT dc.id, dc.name, dc.description, dc.category_type,
                dc.requires_policy, dc.sort_order, dc.is_active,
                dc.created_at, dc.updated_at, 0::bigint AS document_count
         FROM document_categories dc WHERE dc.id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let name = body.name.unwrap_or(existing.name);
    let description = body.description.or(existing.description);
    let category_type = body.category_type.unwrap_or(existing.category_type);
    let requires_policy = body.requires_policy.unwrap_or(existing.requires_policy);
    let sort_order = body.sort_order.unwrap_or(existing.sort_order);
    let is_active = body.is_active.unwrap_or(existing.is_active);

    let row = sqlx::query_as::<_, CategoryRow>(
        "UPDATE document_categories
         SET name=$1, description=$2, category_type=$3, requires_policy=$4,
             sort_order=$5, is_active=$6, updated_at=CURRENT_DATE
         WHERE id=$7
         RETURNING id, name, description, category_type, requires_policy, sort_order,
                   is_active, created_at, updated_at,
                   (SELECT COUNT(*) FROM documents WHERE document_category_id=$7) AS document_count",
    )
    .bind(&name)
    .bind(&description)
    .bind(&category_type)
    .bind(requires_policy)
    .bind(sort_order)
    .bind(is_active)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(category_to_json(&row))
}

// Real handler — axum requires body extractor last
pub async fn update_category_handler(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateCategoryBody>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }
    let v = update_category_impl(&state, id, body).await?;
    Ok(Json(v))
}

pub async fn delete_category(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    let doc_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM documents WHERE document_category_id = $1")
            .bind(id)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;

    if doc_count > 0 {
        return Err(AppError::Conflict(
            "Cannot delete category that has documents".into(),
        ));
    }

    let deleted = sqlx::query("DELETE FROM document_categories WHERE id = $1")
        .bind(id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    if deleted.rows_affected() == 0 {
        return Err(AppError::NotFound);
    }

    Ok(Json(json!({"success": true, "message": "Category deleted"})))
}

pub async fn reorder_categories(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Json(body): Json<ReorderBody>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    for item in &body.categories {
        sqlx::query(
            "UPDATE document_categories SET sort_order = $1, updated_at = CURRENT_DATE WHERE id = $2",
        )
        .bind(item.sort_order)
        .bind(item.id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;
    }

    Ok(Json(json!({"success": true, "message": "Categories reordered"})))
}

pub async fn toggle_category_active(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    if !current_user.is_admin {
        return Err(AppError::Forbidden);
    }

    let row = sqlx::query_as::<_, CategoryRow>(
        "UPDATE document_categories
         SET is_active = NOT is_active, updated_at = CURRENT_DATE
         WHERE id = $1
         RETURNING id, name, description, category_type, requires_policy, sort_order,
                   is_active, created_at, updated_at,
                   (SELECT COUNT(*) FROM documents WHERE document_category_id=$1) AS document_count",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    Ok(Json(category_to_json(&row)))
}

// ─── Client Documents ──────────────────────────────────────────────────────────

pub async fn list_client_documents(
    State(state): State<AppState>,
    Path(code): Path<String>,
    Query(params): Query<ClientDocListParams>,
) -> ApiResult<Json<Value>> {
    let mut conditions = vec![
        "d.client_customer_code = $1".to_string(),
        "d.document_type = 'client'".to_string(),
    ];
    if let Some(cat) = params.category_id {
        conditions.push(format!("d.document_category_id = {cat}"));
    }
    if let Some(pid) = params.policy_id {
        conditions.push(format!("d.policy_id = {pid}"));
    }
    let where_sql = conditions.join(" AND ");

    let sql = format!(
        "SELECT d.id, d.client_customer_code, d.policy_id, d.document_type,
                d.document_category_id, dc.name AS category_name,
                d.filename, d.stored_filename, d.file_path, d.file_size,
                d.mime_type, d.uploaded_by, d.uploaded_at, d.notes,
                d.user_id, d.tax_category_id, d.expense_date, d.expense_amount
         FROM documents d
         LEFT JOIN document_categories dc ON d.document_category_id = dc.id
         WHERE {where_sql}
         ORDER BY d.uploaded_at DESC"
    );

    let rows = sqlx::query_as::<_, DocumentRow>(&sql)
        .bind(&code)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let docs: Vec<Value> = rows.iter().map(doc_to_json).collect();
    Ok(Json(json!({ "documents": docs })))
}

pub async fn upload_client_document(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(code): Path<String>,
    mut multipart: Multipart,
) -> ApiResult<Json<Value>> {
    // Verify client exists
    let client_exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)")
            .bind(&code)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !client_exists {
        return Err(AppError::NotFound);
    }

    let mut file_bytes: Option<Vec<u8>> = None;
    let mut original_filename: Option<String> = None;
    let mut document_category_id: Option<i32> = None;
    let mut policy_id: Option<i32> = None;
    let mut notes: Option<String> = None;

    while let Some(field) = multipart.next_field().await.map_err(|e| {
        AppError::BadRequest(format!("Multipart error: {e}"))
    })? {
        let field_name = field.name().unwrap_or("").to_string();
        match field_name.as_str() {
            "file" => {
                original_filename = field.file_name().map(String::from);
                file_bytes = Some(field.bytes().await.map_err(|e| {
                    AppError::BadRequest(format!("Failed to read file: {e}"))
                })?.to_vec());
            }
            "document_category_id" => {
                let v = field.text().await.unwrap_or_default();
                document_category_id = v.parse().ok();
            }
            "policy_id" => {
                let v = field.text().await.unwrap_or_default();
                policy_id = v.parse().ok();
            }
            "notes" => {
                notes = Some(field.text().await.unwrap_or_default());
            }
            _ => {}
        }
    }

    let file_bytes = file_bytes.ok_or_else(|| AppError::BadRequest("No file provided".into()))?;
    let original_filename =
        original_filename.ok_or_else(|| AppError::BadRequest("No filename".into()))?;
    let cat_id = document_category_id
        .ok_or_else(|| AppError::BadRequest("document_category_id required".into()))?;

    // Validate extension
    let ext = std::path::Path::new(&original_filename)
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();
    if !ALLOWED_EXTENSIONS.contains(&ext.as_str()) {
        return Err(AppError::BadRequest(format!(
            "File type '.{ext}' not allowed"
        )));
    }

    // Determine base dir from system settings or default
    let base_dir = get_documents_base_dir(&state).await;
    let sub_dir = policy_id
        .map(|pid| format!("policy_{pid}"))
        .unwrap_or_else(|| "general".to_string());
    let dir = PathBuf::from(&base_dir)
        .join("clientdocuments")
        .join(&code)
        .join(&sub_dir);

    fs::create_dir_all(&dir).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Failed to create directory: {e}"))
    })?;

    let stored_filename = format!("{}.{}", Uuid::new_v4(), ext);
    let file_path = dir.join(&stored_filename);
    let relative_path = format!(
        "clientdocuments/{}/{}/{}",
        code, sub_dir, stored_filename
    );

    fs::write(&file_path, &file_bytes).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Failed to write file: {e}"))
    })?;

    let file_size = file_bytes.len() as i32;
    let mime_type = mime_for_ext(&ext);

    let row = sqlx::query_as::<_, DocumentRow>(
        "INSERT INTO documents
             (client_customer_code, policy_id, document_category_id, document_type,
              filename, stored_filename, file_path, file_size, mime_type,
              uploaded_by, uploaded_at, notes, user_id, tax_category_id, expense_date, expense_amount)
         VALUES ($1, $2, $3, 'client', $4, $5, $6, $7, $8, $9, CURRENT_DATE, $10, NULL, NULL, NULL, NULL)
         RETURNING id, client_customer_code, policy_id, document_type, document_category_id,
                   NULL::text AS category_name, filename, stored_filename, file_path, file_size,
                   mime_type, uploaded_by, uploaded_at, notes, user_id, tax_category_id,
                   expense_date, expense_amount",
    )
    .bind(&code)
    .bind(policy_id)
    .bind(cat_id)
    .bind(&original_filename)
    .bind(&stored_filename)
    .bind(&relative_path)
    .bind(file_size)
    .bind(mime_type)
    .bind(&current_user.email)
    .bind(notes.as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(doc_to_json(&row)))
}

// ─── General documents list ────────────────────────────────────────────────────

pub async fn list_documents(
    State(state): State<AppState>,
    Query(params): Query<DocListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(25).min(100);
    let offset = (page - 1) * per_page;

    let sort_col = match params.sort.as_deref() {
        Some("filename") => "d.filename",
        Some("uploaded_at") => "d.uploaded_at",
        _ => "d.uploaded_at",
    };
    let order = if params.order.as_deref() == Some("asc") { "ASC" } else { "DESC" };

    let total: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM documents d")
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    let sql = format!(
        "SELECT d.id, d.client_customer_code, d.policy_id, d.document_type,
                d.document_category_id, dc.name AS category_name,
                d.filename, d.stored_filename, d.file_path, d.file_size,
                d.mime_type, d.uploaded_by, d.uploaded_at, d.notes,
                d.user_id, d.tax_category_id, d.expense_date, d.expense_amount
         FROM documents d
         LEFT JOIN document_categories dc ON d.document_category_id = dc.id
         ORDER BY {sort_col} {order}
         LIMIT $1 OFFSET $2"
    );

    let rows = sqlx::query_as::<_, DocumentRow>(&sql)
        .bind(per_page)
        .bind(offset)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let docs: Vec<Value> = rows.iter().map(doc_to_json).collect();
    Ok(Json(json!({
        "documents": docs,
        "total": total,
        "page": page,
        "per_page": per_page,
    })))
}

// ─── Single document operations ───────────────────────────────────────────────

pub async fn get_document(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = fetch_doc_row(&state, id).await?;
    Ok(Json(doc_to_json(&row)))
}

async fn fetch_doc_row(state: &AppState, id: i32) -> ApiResult<DocumentRow> {
    sqlx::query_as::<_, DocumentRow>(
        "SELECT d.id, d.client_customer_code, d.policy_id, d.document_type,
                d.document_category_id, dc.name AS category_name,
                d.filename, d.stored_filename, d.file_path, d.file_size,
                d.mime_type, d.uploaded_by, d.uploaded_at, d.notes,
                d.user_id, d.tax_category_id, d.expense_date, d.expense_amount
         FROM documents d
         LEFT JOIN document_categories dc ON d.document_category_id = dc.id
         WHERE d.id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

async fn stream_document(
    state: &AppState,
    id: i32,
    inline: bool,
) -> ApiResult<Response<Body>> {
    let row = fetch_doc_row(state, id).await?;
    let base_dir = get_documents_base_dir(state).await;
    let full_path = PathBuf::from(&base_dir).join(&row.file_path);

    let bytes = fs::read(&full_path).await.map_err(|_| AppError::NotFound)?;

    let disposition = if inline {
        format!("inline; filename=\"{}\"", row.filename)
    } else {
        format!("attachment; filename=\"{}\"", row.filename)
    };

    let content_type = row
        .mime_type
        .as_deref()
        .unwrap_or("application/octet-stream");

    let mut headers = HeaderMap::new();
    headers.insert(
        header::CONTENT_DISPOSITION,
        HeaderValue::from_str(&disposition).unwrap_or(HeaderValue::from_static("inline")),
    );
    headers.insert(
        header::CONTENT_TYPE,
        HeaderValue::from_str(content_type)
            .unwrap_or(HeaderValue::from_static("application/octet-stream")),
    );

    Ok(Response::builder()
        .status(StatusCode::OK)
        .header(header::CONTENT_DISPOSITION, disposition)
        .header(header::CONTENT_TYPE, content_type)
        .body(Body::from(bytes))
        .unwrap())
}

pub async fn view_document(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Response<Body>> {
    stream_document(&state, id, true).await
}

pub async fn download_document(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Response<Body>> {
    stream_document(&state, id, false).await
}

pub async fn update_document(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<UpdateDocBody>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_doc_row(&state, id).await?;

    let cat_id = body.document_category_id.unwrap_or(existing.document_category_id);
    let notes = body.notes.or(existing.notes);
    let policy_id = body.policy_id.or(existing.policy_id);

    let row = sqlx::query_as::<_, DocumentRow>(
        "UPDATE documents
         SET document_category_id = $1, notes = $2, policy_id = $3
         WHERE id = $4
         RETURNING id, client_customer_code, policy_id, document_type, document_category_id,
                   NULL::text AS category_name, filename, stored_filename, file_path, file_size,
                   mime_type, uploaded_by, uploaded_at, notes, user_id, tax_category_id,
                   expense_date, expense_amount",
    )
    .bind(cat_id)
    .bind(notes.as_deref())
    .bind(policy_id)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(doc_to_json(&row)))
}

pub async fn delete_document(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let row = fetch_doc_row(&state, id).await?;

    let base_dir = get_documents_base_dir(&state).await;
    let full_path = PathBuf::from(&base_dir).join(&row.file_path);
    let _ = fs::remove_file(&full_path).await; // Best-effort delete

    sqlx::query("DELETE FROM documents WHERE id = $1")
        .bind(id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({"success": true, "message": "Document deleted"})))
}

pub async fn reassign_document(
    State(state): State<AppState>,
    _current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<ReassignBody>,
) -> ApiResult<Json<Value>> {
    let exists: bool = sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM documents WHERE id = $1)")
        .bind(id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    sqlx::query("UPDATE documents SET policy_id = $1 WHERE id = $2")
        .bind(body.policy_id)
        .bind(id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    let row = fetch_doc_row(&state, id).await?;
    Ok(Json(doc_to_json(&row)))
}

// ─── Business / Tax Documents ─────────────────────────────────────────────────

pub async fn list_business_documents(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Query(params): Query<BusinessDocListParams>,
) -> ApiResult<Json<Value>> {
    let page = params.page.unwrap_or(1).max(1);
    let per_page = params.per_page.unwrap_or(25).min(100);
    let offset = (page - 1) * per_page;

    let mut conditions = vec![
        format!("d.user_id = {}", current_user.id),
        "d.document_type = 'business'".to_string(),
    ];
    if let Some(year) = params.tax_year {
        conditions.push(format!("EXTRACT(YEAR FROM d.expense_date) = {year}"));
    }
    if let Some(cat) = params.tax_category_id {
        conditions.push(format!("d.tax_category_id = {cat}"));
    }
    let where_sql = conditions.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM documents d WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let sql = format!(
        "SELECT d.id, d.client_customer_code, d.policy_id, d.document_type,
                d.document_category_id, dc.name AS category_name,
                d.filename, d.stored_filename, d.file_path, d.file_size,
                d.mime_type, d.uploaded_by, d.uploaded_at, d.notes,
                d.user_id, d.tax_category_id, d.expense_date, d.expense_amount
         FROM documents d
         LEFT JOIN document_categories dc ON d.document_category_id = dc.id
         WHERE {where_sql}
         ORDER BY d.expense_date DESC
         LIMIT $1 OFFSET $2"
    );

    let rows = sqlx::query_as::<_, DocumentRow>(&sql)
        .bind(per_page)
        .bind(offset)
        .fetch_all(&state.db)
        .await
        .map_err(AppError::Database)?;

    let docs: Vec<Value> = rows.iter().map(doc_to_json).collect();
    Ok(Json(json!({
        "documents": docs,
        "total": total,
        "page": page,
        "per_page": per_page,
    })))
}

pub async fn upload_business_document(
    State(state): State<AppState>,
    current_user: CurrentUser,
    mut multipart: Multipart,
) -> ApiResult<Json<Value>> {
    let mut file_bytes: Option<Vec<u8>> = None;
    let mut original_filename: Option<String> = None;
    let mut document_category_id: Option<i32> = None;
    let mut tax_category_id: Option<i32> = None;
    let mut expense_date: Option<NaiveDate> = None;
    let mut expense_amount: Option<Decimal> = None;
    let mut notes: Option<String> = None;

    while let Some(field) = multipart.next_field().await.map_err(|e| {
        AppError::BadRequest(format!("Multipart error: {e}"))
    })? {
        let field_name = field.name().unwrap_or("").to_string();
        match field_name.as_str() {
            "file" => {
                original_filename = field.file_name().map(String::from);
                file_bytes = Some(field.bytes().await.map_err(|e| {
                    AppError::BadRequest(format!("Failed to read file: {e}"))
                })?.to_vec());
            }
            "document_category_id" => {
                let v = field.text().await.unwrap_or_default();
                document_category_id = v.parse().ok();
            }
            "tax_category_id" => {
                let v = field.text().await.unwrap_or_default();
                tax_category_id = v.parse().ok();
            }
            "expense_date" => {
                let v = field.text().await.unwrap_or_default();
                expense_date = NaiveDate::parse_from_str(&v, "%Y-%m-%d").ok();
            }
            "expense_amount" => {
                let v = field.text().await.unwrap_or_default();
                expense_amount = v.parse().ok();
            }
            "notes" => {
                notes = Some(field.text().await.unwrap_or_default());
            }
            _ => {}
        }
    }

    let file_bytes = file_bytes.ok_or_else(|| AppError::BadRequest("No file provided".into()))?;
    let original_filename =
        original_filename.ok_or_else(|| AppError::BadRequest("No filename".into()))?;
    let cat_id =
        document_category_id.ok_or_else(|| AppError::BadRequest("document_category_id required".into()))?;
    let tax_cat_id =
        tax_category_id.ok_or_else(|| AppError::BadRequest("tax_category_id required".into()))?;
    let exp_date =
        expense_date.ok_or_else(|| AppError::BadRequest("expense_date required".into()))?;

    let ext = std::path::Path::new(&original_filename)
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();
    if !ALLOWED_EXTENSIONS.contains(&ext.as_str()) {
        return Err(AppError::BadRequest(format!("File type '.{ext}' not allowed")));
    }

    let base_dir = get_documents_base_dir(&state).await;
    let dir = PathBuf::from(&base_dir)
        .join("businessdocuments")
        .join(current_user.id.to_string());
    fs::create_dir_all(&dir).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Failed to create directory: {e}"))
    })?;

    let stored_filename = format!("{}.{}", Uuid::new_v4(), ext);
    let file_path = dir.join(&stored_filename);
    let relative_path = format!("businessdocuments/{}/{}", current_user.id, stored_filename);

    fs::write(&file_path, &file_bytes).await.map_err(|e| {
        AppError::Internal(anyhow::anyhow!("Failed to write file: {e}"))
    })?;

    let file_size = file_bytes.len() as i32;
    let mime_type = mime_for_ext(&ext);

    let row = sqlx::query_as::<_, DocumentRow>(
        "INSERT INTO documents
             (user_id, document_category_id, tax_category_id, document_type,
              expense_date, expense_amount, filename, stored_filename, file_path,
              file_size, mime_type, uploaded_by, uploaded_at, notes,
              client_customer_code, policy_id)
         VALUES ($1, $2, $3, 'business', $4, $5, $6, $7, $8, $9, $10, $11, CURRENT_DATE, $12, NULL, NULL)
         RETURNING id, client_customer_code, policy_id, document_type, document_category_id,
                   NULL::text AS category_name, filename, stored_filename, file_path, file_size,
                   mime_type, uploaded_by, uploaded_at, notes, user_id, tax_category_id,
                   expense_date, expense_amount",
    )
    .bind(current_user.id)
    .bind(cat_id)
    .bind(tax_cat_id)
    .bind(exp_date)
    .bind(expense_amount)
    .bind(&original_filename)
    .bind(&stored_filename)
    .bind(&relative_path)
    .bind(file_size)
    .bind(mime_type)
    .bind(&current_user.email)
    .bind(notes.as_deref())
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(doc_to_json(&row)))
}

pub async fn get_tax_summary(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Query(params): Query<TaxQueryParams>,
) -> ApiResult<Json<Value>> {
    let year = params.tax_year;

    #[derive(Debug, sqlx::FromRow)]
    struct TaxSummaryRow {
        tax_category_id: Option<i32>,
        category_value: Option<String>,
        total_amount: Option<Decimal>,
        document_count: Option<i64>,
    }

    let rows = sqlx::query_as::<_, TaxSummaryRow>(
        "SELECT d.tax_category_id,
                tc.value AS category_value,
                COALESCE(SUM(d.expense_amount), 0) AS total_amount,
                COUNT(d.id) AS document_count
         FROM documents d
         LEFT JOIN tax_category tc ON d.tax_category_id = tc.id
         WHERE d.user_id = $1
           AND d.document_type = 'business'
           AND EXTRACT(YEAR FROM d.expense_date) = $2
         GROUP BY d.tax_category_id, tc.value
         ORDER BY total_amount DESC",
    )
    .bind(current_user.id)
    .bind(year)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let total: Decimal = rows.iter().map(|r| r.total_amount.unwrap_or(Decimal::ZERO)).sum();
    let categories: Vec<Value> = rows
        .iter()
        .map(|r| {
            json!({
                "tax_category_id": r.tax_category_id,
                "category": r.category_value,
                "total_amount": r.total_amount.unwrap_or(Decimal::ZERO),
                "document_count": r.document_count.unwrap_or(0),
            })
        })
        .collect();

    Ok(Json(json!({
        "tax_year": year,
        "total": total,
        "categories": categories,
    })))
}

pub async fn get_tax_export_data(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Query(params): Query<TaxQueryParams>,
) -> ApiResult<Json<Value>> {
    let year = params.tax_year;

    let rows = sqlx::query_as::<_, DocumentRow>(
        "SELECT d.id, d.client_customer_code, d.policy_id, d.document_type,
                d.document_category_id, tc.value AS category_name,
                d.filename, d.stored_filename, d.file_path, d.file_size,
                d.mime_type, d.uploaded_by, d.uploaded_at, d.notes,
                d.user_id, d.tax_category_id, d.expense_date, d.expense_amount
         FROM documents d
         LEFT JOIN tax_category tc ON d.tax_category_id = tc.id
         WHERE d.user_id = $1
           AND d.document_type = 'business'
           AND EXTRACT(YEAR FROM d.expense_date) = $2
         ORDER BY d.expense_date ASC",
    )
    .bind(current_user.id)
    .bind(year)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let docs: Vec<Value> = rows.iter().map(doc_to_json).collect();
    Ok(Json(json!({
        "tax_year": year,
        "documents": docs,
    })))
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

async fn get_documents_base_dir(state: &AppState) -> String {
    // Try to read from system_settings, fall back to "docs"
    sqlx::query_scalar::<_, String>(
        "SELECT value FROM system_settings WHERE key = 'documents_base_dir' LIMIT 1",
    )
    .fetch_optional(&state.db)
    .await
    .ok()
    .flatten()
    .unwrap_or_else(|| "docs".to_string())
}

fn mime_for_ext(ext: &str) -> &'static str {
    match ext {
        "pdf" => "application/pdf",
        "docx" => "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "doc" => "application/msword",
        "xlsx" => "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "xls" => "application/vnd.ms-excel",
        "jpg" | "jpeg" => "image/jpeg",
        "png" => "image/png",
        "gif" => "image/gif",
        "tiff" | "tif" => "image/tiff",
        "txt" => "text/plain",
        "csv" => "text/csv",
        _ => "application/octet-stream",
    }
}


