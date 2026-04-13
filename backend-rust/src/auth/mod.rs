pub mod cookies;
pub mod csrf;
pub mod extractor;
pub mod handlers;
pub mod tokens;

use axum::{Router, routing::post};
use crate::state::AppState;

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/api/auth/login",             post(handlers::login))
        .route("/api/auth/logout",            post(handlers::logout))
        .route("/api/auth/refresh",           post(handlers::refresh))
        .route("/api/auth/verify",            axum::routing::get(handlers::verify))
        .route("/api/auth/forgot-password",   post(handlers::forgot_password))
        .route("/api/auth/reset-password",    post(handlers::reset_password))
}
