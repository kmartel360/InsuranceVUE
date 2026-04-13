use axum::{
    Json, Router,
    body::Body,
    extract::{Path, Query, State},
    http::header,
    response::Response,
    routing::{delete, get, post, put},
};
use chrono::NaiveDateTime;
use serde::Deserialize;
use serde_json::{json, Value};
use std::path::PathBuf;
use tokio::fs;

use crate::{
    auth::extractor::CurrentUser,
    error::{ApiResult, AppError},
    state::AppState,
};

pub fn router() -> Router<AppState> {
    Router::new()
        // Client-scoped route (in clients namespace but handled here)
        .route(
            "/api/clients/{code}/commercial-applications",
            get(get_client_applications),
        )
        // Application routes — static sub-paths (/upload) before /{id}
        .route(
            "/api/commercial-applications",
            get(list_applications).post(create_application),
        )
        .route(
            "/api/commercial-applications/{id}/duplicate",
            post(duplicate_application),
        )
        .route(
            "/api/commercial-applications/{id}/generate",
            post(generate_document),
        )
        .route(
            "/api/commercial-applications/{id}/download",
            get(download_document),
        )
        .route(
            "/api/commercial-applications/{id}",
            get(get_application).put(update_application).delete(delete_application),
        )
}

// ─── Row types ─────────────────────────────────────────────────────────────────

#[derive(Debug, sqlx::FromRow)]
struct ApplicationRow {
    id: i32,
    client_customer_code: String,
    application_type: String,
    application_type_id: Option<i32>,
    template_id: Option<i32>,
    enabled_components: Option<Value>,
    enabled_coverages: Option<Value>,
    status: String,
    generated_document_id: Option<i32>,
    created_by: Option<String>,
    created_at: NaiveDateTime,
    updated_at: NaiveDateTime,
    submitted_at: Option<NaiveDateTime>,
}

#[derive(Debug, sqlx::FromRow)]
struct ApplicationWithDataRow {
    id: i32,
    client_customer_code: String,
    application_type: String,
    application_type_id: Option<i32>,
    template_id: Option<i32>,
    enabled_components: Option<Value>,
    enabled_coverages: Option<Value>,
    status: String,
    form_data: Option<Value>,
    generated_document_id: Option<i32>,
    created_by: Option<String>,
    created_at: NaiveDateTime,
    updated_at: NaiveDateTime,
    submitted_at: Option<NaiveDateTime>,
}

fn app_row_to_json(r: &ApplicationRow) -> Value {
    json!({
        "id": r.id,
        "client_customer_code": r.client_customer_code,
        "application_type": r.application_type,
        "application_type_id": r.application_type_id,
        "template_id": r.template_id,
        "enabled_components": r.enabled_components,
        "enabled_coverages": r.enabled_coverages,
        "status": r.status,
        "generated_document_id": r.generated_document_id,
        "created_by": r.created_by,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "submitted_at": r.submitted_at,
    })
}

fn app_with_data_to_json(r: &ApplicationWithDataRow, include_form_data: bool) -> Value {
    let mut obj = json!({
        "id": r.id,
        "client_customer_code": r.client_customer_code,
        "application_type": r.application_type,
        "application_type_id": r.application_type_id,
        "template_id": r.template_id,
        "enabled_components": r.enabled_components,
        "enabled_coverages": r.enabled_coverages,
        "status": r.status,
        "generated_document_id": r.generated_document_id,
        "created_by": r.created_by,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "submitted_at": r.submitted_at,
    });
    if include_form_data {
        obj["form_data"] = r.form_data.clone().unwrap_or(json!({}));
    }
    obj
}

// ─── Query params ─────────────────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct ListParams {
    pub client_code: Option<String>,
    pub status: Option<String>,
    pub application_type: Option<String>,
    pub limit: Option<i64>,
    pub offset: Option<i64>,
}

#[derive(Debug, Deserialize)]
pub struct GetParams {
    pub include_document: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct CreateBody {
    pub client_customer_code: String,
    pub application_type_id: i32,
    pub form_data: Option<Value>,
    pub created_by: Option<String>,
    pub status: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct UpdateBody {
    pub form_data: Option<Value>,
    pub status: Option<String>,
    pub application_type: Option<String>,
    pub application_type_id: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct DuplicateBody {
    pub created_by: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct GenerateBody {
    pub uploaded_by: Option<String>,
}

// ─── Handlers ─────────────────────────────────────────────────────────────────

pub async fn list_applications(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> ApiResult<Json<Value>> {
    let limit = params.limit.unwrap_or(50).min(500);
    let offset = params.offset.unwrap_or(0);

    let mut conditions = vec!["1=1".to_string()];
    if let Some(cc) = &params.client_code {
        conditions.push(format!("client_customer_code = '{cc}'"));
    }
    if let Some(s) = &params.status {
        conditions.push(format!("status = '{s}'"));
    }
    if let Some(at) = &params.application_type {
        conditions.push(format!("application_type = '{at}'"));
    }
    let where_sql = conditions.join(" AND ");

    let total: i64 = sqlx::query_scalar(&format!(
        "SELECT COUNT(*) FROM commercial_applications WHERE {where_sql}"
    ))
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    let rows = sqlx::query_as::<_, ApplicationRow>(&format!(
        "SELECT id, client_customer_code, application_type, application_type_id, template_id,
                enabled_components, enabled_coverages, status, generated_document_id,
                created_by, created_at, updated_at, submitted_at
         FROM commercial_applications
         WHERE {where_sql}
         ORDER BY updated_at DESC
         LIMIT $1 OFFSET $2"
    ))
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = rows.iter().map(app_row_to_json).collect();
    Ok(Json(json!({ "data": data, "total": total, "limit": limit, "offset": offset })))
}

pub async fn get_application(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Query(params): Query<GetParams>,
) -> ApiResult<Json<Value>> {
    let row = fetch_application_row(&state, id).await?;
    let include_doc = params.include_document.as_deref() == Some("true");
    let mut result = app_with_data_to_json(&row, true);

    if include_doc {
        if let Some(doc_id) = row.generated_document_id {
            #[derive(sqlx::FromRow)]
            struct DocRow {
                id: i32,
                filename: String,
                file_path: String,
                mime_type: Option<String>,
                file_size: Option<i32>,
                uploaded_at: Option<NaiveDateTime>,
            }
            let doc = sqlx::query_as::<_, DocRow>(
                "SELECT id, filename, file_path, mime_type, file_size, uploaded_at
                 FROM documents WHERE id = $1",
            )
            .bind(doc_id)
            .fetch_optional(&state.db)
            .await
            .map_err(AppError::Database)?;

            if let Some(d) = doc {
                result["document"] = json!({
                    "id": d.id,
                    "filename": d.filename,
                    "file_path": d.file_path,
                    "mime_type": d.mime_type,
                    "file_size": d.file_size,
                    "uploaded_at": d.uploaded_at,
                });
            }
        }
    }

    Ok(Json(result))
}

pub async fn create_application(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Json(body): Json<CreateBody>,
) -> ApiResult<Json<Value>> {
    // Verify client exists
    let client_exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)",
    )
    .bind(&body.client_customer_code)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if !client_exists {
        return Err(AppError::NotFound);
    }

    // Get application type code for legacy field
    #[derive(sqlx::FromRow)]
    struct TypeRow {
        code: String,
    }
    let app_type = sqlx::query_as::<_, TypeRow>(
        "SELECT code FROM commapp_application_types WHERE id = $1",
    )
    .bind(body.application_type_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let form_data_str = serde_json::to_value(body.form_data.unwrap_or(json!({}))).unwrap_or(json!({}));
    let status = body.status.as_deref().unwrap_or("draft");
    let created_by = body.created_by.as_deref().unwrap_or(&current_user.email);

    let row = sqlx::query_as::<_, ApplicationWithDataRow>(
        "INSERT INTO commercial_applications
             (client_customer_code, application_type, application_type_id, form_data,
              created_by, status, created_at, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, NOW(), NOW())
         RETURNING id, client_customer_code, application_type, application_type_id, template_id,
                   enabled_components, enabled_coverages, status, form_data,
                   generated_document_id, created_by, created_at, updated_at, submitted_at",
    )
    .bind(&body.client_customer_code)
    .bind(&app_type.code)
    .bind(body.application_type_id)
    .bind(form_data_str)
    .bind(created_by)
    .bind(status)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(app_with_data_to_json(&row, true)))
}

pub async fn update_application(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(body): Json<UpdateBody>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_application_row(&state, id).await?;

    // Status validation
    if let Some(s) = &body.status {
        let valid = ["draft", "completed", "submitted", "bound"];
        if !valid.contains(&s.as_str()) {
            return Err(AppError::BadRequest(format!(
                "Invalid status. Must be one of: {}",
                valid.join(", ")
            )));
        }
    }

    // Deep-merge form_data
    let merged_form_data: Value = if let Some(incoming) = &body.form_data {
        let mut existing_data = existing.form_data.clone().unwrap_or(json!({}));
        if let (Some(existing_obj), Some(incoming_obj)) =
            (existing_data.as_object_mut(), incoming.as_object())
        {
            for (k, v) in incoming_obj {
                if let (Some(ev), Some(iv)) = (existing_obj.get(k), v.as_object()) {
                    if let Some(ev_obj) = ev.as_object().cloned() {
                        let mut merged = ev_obj;
                        for (ik, iv2) in iv {
                            merged.insert(ik.clone(), iv2.clone());
                        }
                        existing_obj.insert(k.clone(), Value::Object(merged));
                        continue;
                    }
                }
                existing_obj.insert(k.clone(), v.clone());
            }
            Value::Object(existing_obj.clone())
        } else {
            incoming.clone()
        }
    } else {
        existing.form_data.clone().unwrap_or(json!({}))
    };

    // Resolve application_type string if new type_id provided
    let (new_type_str, new_type_id) = if let Some(type_id) = body.application_type_id {
        #[derive(sqlx::FromRow)]
        struct TypeRow { code: String }
        let t = sqlx::query_as::<_, TypeRow>(
            "SELECT code FROM commapp_application_types WHERE id = $1",
        )
        .bind(type_id)
        .fetch_optional(&state.db)
        .await
        .map_err(AppError::Database)?;
        (
            t.map(|r| r.code).unwrap_or(existing.application_type.clone()),
            Some(type_id),
        )
    } else if let Some(at) = &body.application_type {
        (at.clone(), existing.application_type_id)
    } else {
        (existing.application_type.clone(), existing.application_type_id)
    };

    let new_status = body.status.as_deref().unwrap_or(&existing.status).to_string();
    let submit_clause = if new_status == "submitted" && existing.submitted_at.is_none() {
        ", submitted_at = NOW()"
    } else {
        ""
    };

    let sql = format!(
        "UPDATE commercial_applications
         SET form_data = $1, status = $2, application_type = $3,
             application_type_id = $4, updated_at = NOW(){submit_clause}
         WHERE id = $5
         RETURNING id, client_customer_code, application_type, application_type_id, template_id,
                   enabled_components, enabled_coverages, status, form_data,
                   generated_document_id, created_by, created_at, updated_at, submitted_at"
    );

    let row = sqlx::query_as::<_, ApplicationWithDataRow>(&sql)
        .bind(merged_form_data)
        .bind(&new_status)
        .bind(&new_type_str)
        .bind(new_type_id)
        .bind(id)
        .fetch_one(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(app_with_data_to_json(&row, true)))
}

pub async fn delete_application(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Json<Value>> {
    let existing = fetch_application_row(&state, id).await?;
    if existing.status != "draft" {
        return Err(AppError::BadRequest(
            "Can only delete draft applications".into(),
        ));
    }

    sqlx::query("DELETE FROM commercial_applications WHERE id = $1")
        .bind(id)
        .execute(&state.db)
        .await
        .map_err(AppError::Database)?;

    Ok(Json(json!({"success": true})))
}

pub async fn duplicate_application(
    State(state): State<AppState>,
    current_user: CurrentUser,
    Path(id): Path<i32>,
    Json(body): Json<Option<DuplicateBody>>,
) -> ApiResult<Json<Value>> {
    let original = fetch_application_row(&state, id).await?;
    let created_by = body
        .and_then(|b| b.created_by)
        .unwrap_or_else(|| current_user.email.clone());

    let row = sqlx::query_as::<_, ApplicationWithDataRow>(
        "INSERT INTO commercial_applications
             (client_customer_code, application_type, application_type_id, form_data,
              created_by, status, created_at, updated_at)
         SELECT client_customer_code, application_type, application_type_id, form_data,
                $1, 'draft', NOW(), NOW()
         FROM commercial_applications WHERE id = $2
         RETURNING id, client_customer_code, application_type, application_type_id, template_id,
                   enabled_components, enabled_coverages, status, form_data,
                   generated_document_id, created_by, created_at, updated_at, submitted_at",
    )
    .bind(&created_by)
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(app_with_data_to_json(&row, true)))
}

pub async fn generate_document(
    State(state): State<AppState>,
    Path(id): Path<i32>,
    Json(_body): Json<Option<GenerateBody>>,
) -> ApiResult<Json<Value>> {
    // Verify application exists
    let exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM commercial_applications WHERE id = $1)",
    )
    .bind(id)
    .fetch_one(&state.db)
    .await
    .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    // Document generation requires the Python docx service.
    // Return a clear message indicating the caller should use the Flask endpoint.
    Ok(Json(json!({
        "success": false,
        "message": "Document generation requires the Python service. Use POST /api/commercial-applications/{id}/generate on the Flask backend.",
        "application_id": id,
    })))
}

pub async fn download_document(
    State(state): State<AppState>,
    Path(id): Path<i32>,
) -> ApiResult<Response> {
    let row = fetch_application_row_raw(&state, id).await?;

    let doc_id = row.generated_document_id.ok_or_else(|| AppError::NotFound)?;

    #[derive(sqlx::FromRow)]
    struct DocRow {
        filename: String,
        file_path: String,
        mime_type: Option<String>,
    }
    let doc = sqlx::query_as::<_, DocRow>(
        "SELECT filename, file_path, mime_type FROM documents WHERE id = $1",
    )
    .bind(doc_id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)?;

    let base_dir = get_docs_base_dir(&state).await;
    let full_path = PathBuf::from(&base_dir).join(&doc.file_path);

    let bytes = fs::read(&full_path).await.map_err(|_| AppError::NotFound)?;

    let mime = doc
        .mime_type
        .as_deref()
        .unwrap_or("application/octet-stream")
        .to_string();
    let disposition = format!("attachment; filename=\"{}\"", doc.filename);

    Response::builder()
        .status(200)
        .header(header::CONTENT_TYPE, mime)
        .header(header::CONTENT_DISPOSITION, disposition)
        .body(Body::from(bytes))
        .map_err(|e| AppError::Internal(anyhow::anyhow!("Response build error: {e}")))
}

pub async fn get_client_applications(
    State(state): State<AppState>,
    Path(code): Path<String>,
) -> ApiResult<Json<Value>> {
    // Verify client exists
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM client WHERE customer_code = $1)")
            .bind(&code)
            .fetch_one(&state.db)
            .await
            .map_err(AppError::Database)?;
    if !exists {
        return Err(AppError::NotFound);
    }

    let rows = sqlx::query_as::<_, ApplicationRow>(
        "SELECT id, client_customer_code, application_type, application_type_id, template_id,
                enabled_components, enabled_coverages, status, generated_document_id,
                created_by, created_at, updated_at, submitted_at
         FROM commercial_applications
         WHERE client_customer_code = $1
         ORDER BY updated_at DESC",
    )
    .bind(&code)
    .fetch_all(&state.db)
    .await
    .map_err(AppError::Database)?;

    let data: Vec<Value> = rows.iter().map(app_row_to_json).collect();
    Ok(Json(json!({ "data": data, "total": data.len() })))
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

async fn fetch_application_row(state: &AppState, id: i32) -> ApiResult<ApplicationWithDataRow> {
    sqlx::query_as::<_, ApplicationWithDataRow>(
        "SELECT id, client_customer_code, application_type, application_type_id, template_id,
                enabled_components, enabled_coverages, status, form_data, generated_document_id,
                created_by, created_at, updated_at, submitted_at
         FROM commercial_applications WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

async fn fetch_application_row_raw(state: &AppState, id: i32) -> ApiResult<ApplicationRow> {
    sqlx::query_as::<_, ApplicationRow>(
        "SELECT id, client_customer_code, application_type, application_type_id, template_id,
                enabled_components, enabled_coverages, status, generated_document_id,
                created_by, created_at, updated_at, submitted_at
         FROM commercial_applications WHERE id = $1",
    )
    .bind(id)
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::NotFound)
}

async fn get_docs_base_dir(state: &AppState) -> String {
    sqlx::query_scalar::<_, String>(
        "SELECT value FROM system_settings WHERE key = 'documents_base_dir' LIMIT 1",
    )
    .fetch_optional(&state.db)
    .await
    .ok()
    .flatten()
    .unwrap_or_else(|| "instance".to_string())
}
