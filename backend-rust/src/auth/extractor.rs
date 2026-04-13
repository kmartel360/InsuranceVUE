use axum::{
    extract::{FromRef, FromRequestParts},
    http::request::Parts,
};
use axum_extra::extract::cookie::CookieJar;

use crate::{error::AppError, state::AppState};
use super::{cookies::ACCESS_TOKEN_COOKIE, tokens::verify_access_token};

/// Authenticated user — injected into handlers via Axum's extractor system.
///
/// Extraction order (mirrors Flask `verify_bearer_token` / `load_user_from_token`):
/// 1. `access_token` httpOnly cookie
/// 2. `Authorization: Bearer <token>` header
///
/// Returns `AppError::Unauthorized` when no valid token is found.
#[derive(Debug, Clone)]
pub struct CurrentUser {
    pub id: i32,
    pub email: String,
    pub username: String,
    /// `true` when the user has is_admin = true in the DB.
    /// Loaded during extraction so handlers don't need an extra DB round-trip.
    pub is_admin: bool,
    /// Branch the user belongs to (used for policy/event assignment defaults).
    pub branch_id: Option<i32>,
}

impl<S> FromRequestParts<S> for CurrentUser
where
    AppState: FromRef<S>,
    S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let app_state = AppState::from_ref(state);
        let secret = &app_state.config.secret_key;

        // ─ 1. Try httpOnly cookie ─────────────────────────────────────────
        let jar = CookieJar::from_headers(&parts.headers);
        let cookie_token = jar
            .get(ACCESS_TOKEN_COOKIE)
            .map(|c| c.value().to_owned());

        // ─ 2. Fall back to Bearer header ──────────────────────────────────
        let bearer_token = parts
            .headers
            .get(axum::http::header::AUTHORIZATION)
            .and_then(|v| v.to_str().ok())
            .and_then(|s| s.strip_prefix("Bearer "))
            .map(str::to_owned);

        let raw_token = cookie_token.or(bearer_token).ok_or(AppError::Unauthorized)?;

        let claims =
            verify_access_token(&raw_token, secret).ok_or(AppError::Unauthorized)?;

        // ─ 3. Check blacklist ─────────────────────────────────────────────
        let blacklisted: bool = sqlx::query_scalar!(
            "SELECT EXISTS(SELECT 1 FROM token_blacklist WHERE jti = $1::text)",
            claims.jti,
        )
        .fetch_one(&app_state.db)
        .await
        .map_err(AppError::Database)?
        .unwrap_or(false);

        if blacklisted {
            return Err(AppError::Unauthorized);
        }

        // ─ 4. Load user from DB ───────────────────────────────────────────
        let row = sqlx::query!(
            "SELECT id, email, username, active, is_admin, branch_id FROM users WHERE id = $1",
            claims.user_id,
        )
        .fetch_optional(&app_state.db)
        .await
        .map_err(AppError::Database)?
        .ok_or(AppError::Unauthorized)?;

        if !row.active.unwrap_or(false) {
            return Err(AppError::Unauthorized);
        }

        Ok(CurrentUser {
            id: row.id,
            email: row.email,
            username: row.username.unwrap_or_default(),
            is_admin: row.is_admin.unwrap_or(false),
            branch_id: row.branch_id,
        })
    }
}

/// Optional variant — handlers that can serve both anonymous and authenticated users.
pub struct OptionalUser(pub Option<CurrentUser>);

impl<S> FromRequestParts<S> for OptionalUser
where
    AppState: FromRef<S>,
    S: Send + Sync,
{
    type Rejection = std::convert::Infallible;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        Ok(OptionalUser(
            CurrentUser::from_request_parts(parts, state)
                .await
                .ok()
                .map(|u: CurrentUser| u),
        ))
    }
}
