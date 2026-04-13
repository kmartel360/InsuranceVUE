use anyhow::Context;
use sqlx::{postgres::PgPoolOptions, PgPool};

/// Build a SQLx `PgPool` from a `DATABASE_URL`.
///
/// Uses the same Postgres database as the Flask backend.
/// Alembic handles all schema migrations — do NOT run sqlx-migrate here.
pub async fn connect(database_url: &str) -> anyhow::Result<PgPool> {
    PgPoolOptions::new()
        .max_connections(20)
        .acquire_timeout(std::time::Duration::from_secs(5))
        .connect(database_url)
        .await
        .with_context(|| format!("Failed to connect to {database_url}"))
}
