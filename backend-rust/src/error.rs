use axum::{
    http::StatusCode,
    response::{IntoResponse, Json, Response},
};
use serde_json::json;
use thiserror::Error;

/// Application-level error type.
///
/// Every variant maps to an HTTP status code and a JSON body that matches the
/// Flask response shape: `{"success": false, "error": "<label>", "message": "<detail>"}`.
///
/// **Internal sub-errors** (e.g. sqlx / IO) are logged but NOT forwarded to the
/// client in production — only a generic 500 message is sent.
#[derive(Debug, Error)]
pub enum AppError {
    // ── 400 ───────────────────────────────────────────────────────────────
    #[error("Bad request: {0}")]
    BadRequest(String),

    // ── 401 ───────────────────────────────────────────────────────────────
    #[error("Authentication required")]
    Unauthorized,

    // ── 403 ───────────────────────────────────────────────────────────────
    #[error("Forbidden")]
    Forbidden,

    // ── 404 ───────────────────────────────────────────────────────────────
    #[error("Not found")]
    NotFound,

    // ── 409 ───────────────────────────────────────────────────────────────
    /// Optimistic-locking conflict — mirrors Flask HTTP 409 body exactly so
    /// the frontend `VERSION_CONFLICT` interceptor fires as expected.
    #[error("Version conflict")]
    VersionConflict {
        current_version: i32,
        provided_version: i32,
    },

    #[error("Conflict: {0}")]
    Conflict(String),

    // ── 422 ───────────────────────────────────────────────────────────────
    #[error("Validation failed: {0}")]
    Validation(String),

    // ── 500 ───────────────────────────────────────────────────────────────
    #[error("Database error")]
    Database(#[from] sqlx::Error),

    #[error("Internal server error")]
    Internal(#[from] anyhow::Error),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        use AppError::*;

        let (status, body) = match &self {
            BadRequest(msg) => (
                StatusCode::BAD_REQUEST,
                json!({ "success": false, "error": "Bad request", "message": msg }),
            ),
            Unauthorized => (
                StatusCode::UNAUTHORIZED,
                json!({ "success": false, "error": "Authentication required" }),
            ),
            Forbidden => (
                StatusCode::FORBIDDEN,
                json!({ "success": false, "error": "Forbidden" }),
            ),
            NotFound => (
                StatusCode::NOT_FOUND,
                json!({ "success": false, "error": "Not found" }),
            ),
            VersionConflict { current_version, provided_version } => (
                StatusCode::CONFLICT,
                json!({
                    "success": false,
                    "error": "Version conflict",
                    "current_version": current_version,
                    "provided_version": provided_version,
                }),
            ),
            Conflict(msg) => (
                StatusCode::CONFLICT,
                json!({ "success": false, "error": "Conflict", "message": msg }),
            ),
            Validation(msg) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                json!({ "success": false, "error": "Validation failed", "message": msg }),
            ),
            Database(e) => {
                tracing::error!(error = %e, "Database error");
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    json!({ "success": false, "error": "Internal server error" }),
                )
            }
            Internal(e) => {
                tracing::error!(error = %e, "Internal error");
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    json!({ "success": false, "error": "Internal server error" }),
                )
            }
        };

        (status, Json(body)).into_response()
    }
}

/// Convenience alias — every handler returns this.
pub type ApiResult<T> = Result<T, AppError>;
