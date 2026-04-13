use axum::{Router, Json, routing::get};
use serde_json::json;
use crate::state::AppState;

pub fn router() -> Router<AppState> {
    Router::new().route("/health", get(health))
}

async fn health() -> Json<serde_json::Value> {
    Json(json!({
        "status": "ok",
        "backend": "rust"
    }))
}
