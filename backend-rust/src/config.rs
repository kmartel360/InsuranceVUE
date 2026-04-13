use anyhow::{Context, Result};
use std::sync::Arc;

/// Runtime configuration loaded from environment variables.
///
/// Load once at startup with `Config::from_env()`, then wrap in `Arc<Config>`
/// and attach to `AppState`.
#[derive(Debug, Clone)]
pub struct Config {
    // ── Server ────────────────────────────────────────────────────────────
    pub port: u16,

    // ── Database ──────────────────────────────────────────────────────────
    pub database_url: String,

    // ── Secrets ───────────────────────────────────────────────────────────
    /// Symmetric key for JWT signing (HS256). Must match Flask `SECRET_KEY`.
    pub secret_key: String,

    // ── Environment ───────────────────────────────────────────────────────
    /// "development" | "production".  Controls:
    ///   - `Secure` flag on cookies (true in production)
    ///   - panic-mode logging
    pub flask_env: String,

    // ── CORS ─────────────────────────────────────────────────────────────
    /// Comma-separated list of allowed origins.
    /// e.g. "http://localhost:5173,http://localhost:5175"
    pub cors_origins: Vec<String>,

    // ── Email ─────────────────────────────────────────────────────────────
    pub gmail_user: String,
    pub gmail_app_password: String,

    // ── Frontend ──────────────────────────────────────────────────────────
    /// Base URL of the Vue frontend — used in password-reset e-mail links.
    pub frontend_url: String,

    // ── JWT ───────────────────────────────────────────────────────────────
    pub jwt_expiration_hours: i64,
    pub refresh_expiration_days: i64,

    // ── File paths ───────────────────────────────────────────────────────
    pub upload_folder: String,
    pub template_folder: String,
}

impl Config {
    pub fn from_env() -> Result<Arc<Self>> {
        Ok(Arc::new(Self {
            port: env_parse("PORT", 5001)?,
            database_url: required("DATABASE_URL")?,
            secret_key: required("SECRET_KEY")?,
            flask_env: env_or("FLASK_ENV", "development"),
            cors_origins: env_or("CORS_ORIGINS", "http://localhost:5173,http://localhost:5174,http://localhost:5175")
                .split(',')
                .map(|s| s.trim().to_owned())
                .collect(),
            gmail_user: env_or("GMAIL_USER", ""),
            gmail_app_password: env_or("GMAIL_APP_PASSWORD", ""),
            frontend_url: env_or("FRONTEND_URL", "http://localhost:5175"),
            jwt_expiration_hours: env_parse("JWT_EXPIRATION_HOURS", 1)?,
            refresh_expiration_days: env_parse("REFRESH_EXPIRATION_DAYS", 30)?,
            upload_folder: env_or("UPLOAD_FOLDER", "../docs"),
            template_folder: env_or("TEMPLATE_FOLDER", "../instance/document_templates"),
        }))
    }

    /// Returns `true` when running with Secure cookies enabled.
    pub fn is_production(&self) -> bool {
        self.flask_env.to_ascii_lowercase() == "production"
    }
}

// ─── helpers ────────────────────────────────────────────────────────────────

fn required(key: &str) -> Result<String> {
    std::env::var(key).with_context(|| format!("Missing required env var: {key}"))
}

fn env_or(key: &str, default: &str) -> String {
    std::env::var(key).unwrap_or_else(|_| default.to_owned())
}

fn env_parse<T: std::str::FromStr>(key: &str, default: T) -> Result<T>
where
    T::Err: std::error::Error + Send + Sync + 'static,
{
    match std::env::var(key) {
        Ok(val) => val.parse::<T>().with_context(|| format!("Invalid value for {key}: {val:?}")),
        Err(_) => Ok(default),
    }
}
