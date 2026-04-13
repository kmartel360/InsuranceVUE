use std::sync::Arc;

use lettre::{AsyncSmtpTransport, Tokio1Executor};
use sqlx::PgPool;

use crate::config::Config;

/// Shared application state injected into every handler via Axum's `State` extractor.
///
/// Cheap to clone — all expensive fields are behind `Arc` / shared handles.
#[derive(Clone)]
pub struct AppState {
    /// PostgreSQL connection pool (SQLx).
    pub db: PgPool,

    /// Runtime configuration (read-only after startup).
    pub config: Arc<Config>,

    /// Optional SMTP transport.  `None` when `GMAIL_USER` is not configured.
    pub mailer: Option<Arc<AsyncSmtpTransport<Tokio1Executor>>>,
}
