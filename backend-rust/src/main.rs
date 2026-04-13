mod auth;
mod config;
mod db;
mod error;
mod routes;
mod services;
mod state;

use std::sync::Arc;

use axum::{Router, http::Method};
use lettre::{
    AsyncSmtpTransport, Tokio1Executor,
    transport::smtp::authentication::Credentials,
};
use tower::ServiceBuilder;
use tower_http::{
    compression::CompressionLayer,
    cors::{AllowOrigin, CorsLayer},
    request_id::{MakeRequestUuid, SetRequestIdLayer},
    trace::TraceLayer,
};
use tracing::info;

use config::Config;
use state::AppState;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    // ── .env ──────────────────────────────────────────────────────────────
    dotenvy::dotenv().ok(); // silently ignore missing .env

    // ── Tracing ───────────────────────────────────────────────────────────
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "info".into()),
        )
        .init();

    // ── Config ────────────────────────────────────────────────────────────
    let config = Config::from_env()?;

    // ── Database ──────────────────────────────────────────────────────────
    info!("Connecting to database…");
    let db = db::connect(&config.database_url).await?;

    // ── Mailer ────────────────────────────────────────────────────────────
    let mailer: Option<Arc<AsyncSmtpTransport<Tokio1Executor>>> = if !config.gmail_user.is_empty() {
        let creds = Credentials::new(
            config.gmail_user.clone(),
            config.gmail_app_password.clone(),
        );
        let transport = AsyncSmtpTransport::<Tokio1Executor>::relay("smtp.gmail.com")?
            .credentials(creds)
            .build();
        Some(Arc::new(transport))
    } else {
        tracing::warn!("GMAIL_USER not set — email sending disabled");
        None
    };

    // ── App state ─────────────────────────────────────────────────────────
    let state = AppState {
        db,
        config: config.clone(),
        mailer,
    };

    // ── CORS ─────────────────────────────────────────────────────────────
    let allowed_origins: Vec<axum::http::HeaderValue> = config
        .cors_origins
        .iter()
        .filter_map(|o| o.parse().ok())
        .collect();

    let cors = CorsLayer::new()
        .allow_origin(AllowOrigin::list(allowed_origins))
        .allow_methods([
            Method::GET,
            Method::POST,
            Method::PUT,
            Method::PATCH,
            Method::DELETE,
            Method::OPTIONS,
        ])
        .allow_headers([
            axum::http::header::CONTENT_TYPE,
            axum::http::header::AUTHORIZATION,
            axum::http::header::HeaderName::from_static("x-operator"),
            axum::http::header::HeaderName::from_static("x-csrf-token"),
        ])
        .allow_credentials(true)
        .expose_headers([
            axum::http::header::HeaderName::from_static("x-csrf-token"),
        ]);

    // ── Router ────────────────────────────────────────────────────────────
    let router = Router::new()
        .merge(routes::router())
        .merge(auth::router())
        .with_state(state)
        .layer(
            ServiceBuilder::new()
                .layer(SetRequestIdLayer::x_request_id(MakeRequestUuid))
                .layer(TraceLayer::new_for_http())
                .layer(cors)
                .layer(CompressionLayer::new()),
        );

    // ── Bind ──────────────────────────────────────────────────────────────
    let addr = format!("0.0.0.0:{}", config.port);
    let listener = tokio::net::TcpListener::bind(&addr).await?;
    info!("Rust backend listening on http://{addr}");

    axum::serve(listener, router).await?;
    Ok(())
}

