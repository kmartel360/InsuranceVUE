use axum::{
    Json,
    extract::State,
    response::IntoResponse,
};
use axum_extra::extract::cookie::CookieJar;
use chrono::{Duration, Utc};
use serde::{Deserialize, Serialize};
use serde_json::json;

use crate::{
    error::{AppError, ApiResult},
    state::AppState,
};
use super::{
    cookies::{REFRESH_TOKEN_COOKIE, build_auth_cookies, build_clear_cookies},
    extractor::CurrentUser,
    tokens::{
        generate_access_token, generate_refresh_token, generate_password_reset_token,
        verify_password_reset_token, verify_refresh_token,
    },
};

// ─── Request / Response types ────────────────────────────────────────────────

#[derive(Debug, Deserialize)]
pub struct LoginRequest {
    pub email: String,
    pub password: String,
}

#[derive(Debug, Deserialize)]
pub struct ForgotPasswordRequest {
    pub email: String,
}

#[derive(Debug, Deserialize)]
pub struct ResetPasswordRequest {
    pub token: String,
    pub new_password: String,
}

#[derive(Debug, Serialize)]
pub struct UserPayload {
    pub id: i32,
    pub email: String,
    pub username: String,
    pub is_admin: bool,
}

// ─── POST /api/auth/login ────────────────────────────────────────────────────

pub async fn login(
    State(state): State<AppState>,
    Json(body): Json<LoginRequest>,
) -> ApiResult<impl IntoResponse> {
    // 1. Look up the user by e-mail (case-insensitive)
    let row = sqlx::query!(
        "SELECT id, email, username, password, active, is_admin FROM users WHERE LOWER(email) = LOWER($1)",
        body.email.trim(),
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or_else(|| AppError::Unauthorized)?; // don't leak "no such user"

    if !row.active.unwrap_or(false) {
        return Err(AppError::Unauthorized);
    }

    // 2. Verify password (argon2-cffi compatible)
    let hash = row.password.as_str();
    let is_valid = argon2_verify(hash, &body.password);
    if !is_valid {
        return Err(AppError::Unauthorized);
    }

    // 3. Generate tokens
    let access = generate_access_token(
        row.id,
        &row.email,
        row.username.as_deref().unwrap_or(&row.email),
        &state.config.secret_key,
        state.config.jwt_expiration_hours,
    )
    .map_err(|e| AppError::Internal(e))?;

    let (refresh, refresh_jti) = generate_refresh_token(
        row.id,
        &state.config.secret_key,
        state.config.refresh_expiration_days,
    )
    .map_err(|e| AppError::Internal(e))?;

    // 4. Persist refresh token JTI
    let now = Utc::now().naive_utc();
    let expires_at = (Utc::now() + Duration::days(state.config.refresh_expiration_days)).naive_utc();
    sqlx::query!(
        "INSERT INTO refresh_tokens (jti, user_id, issued_at, expires_at, revoked) VALUES ($1, $2, $3, $4, $5)",
        refresh_jti,
        row.id,
        now,
        expires_at,
        false,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    // 5. Set cookies
    let access_secs = state.config.jwt_expiration_hours * 3600;
    let refresh_secs = state.config.refresh_expiration_days * 86400;
    let secure = state.config.is_production();
    let (cookie_headers, csrf) =
        build_auth_cookies(&access, &refresh, access_secs, refresh_secs, secure);

    let user = UserPayload {
        id:       row.id,
        email:    row.email.clone(),
        username: row.username.clone().unwrap_or_else(|| row.email.clone()),
        is_admin: row.is_admin.unwrap_or(false),
    };

    let mut response = Json(json!({
        "message": "Login successful",
        "user": user,
        "csrf_token": csrf
    }))
    .into_response();

    response.headers_mut().extend(cookie_headers);
    Ok(response)
}

// ─── POST /api/auth/logout ───────────────────────────────────────────────────

pub async fn logout(
    State(state): State<AppState>,
    user: CurrentUser,
    jar: CookieJar,
) -> ApiResult<impl IntoResponse> {
    // Optionally blacklist the access token (if we have the JTI)
    // For simplicity we just clear the cookies; the short expiry mitigates risk.
    let _ = (user, jar); // suppress unused warnings

    let secure = state.config.is_production();
    let mut response = Json(json!({ "success": true })).into_response();
    response.headers_mut().extend(build_clear_cookies(secure));
    Ok(response)
}

// ─── POST /api/auth/refresh ──────────────────────────────────────────────────

pub async fn refresh(
    State(state): State<AppState>,
    jar: CookieJar,
) -> ApiResult<impl IntoResponse> {
    let token_str = jar
        .get(REFRESH_TOKEN_COOKIE)
        .map(|c| c.value().to_owned())
        .ok_or(AppError::Unauthorized)?;

    let claims =
        verify_refresh_token(&token_str, &state.config.secret_key).ok_or(AppError::Unauthorized)?;

    // Check that the token's JTI is in the DB and not revoked
    let row = sqlx::query!(
        "SELECT id, revoked FROM refresh_tokens WHERE jti = $1",
        claims.jti,
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::Unauthorized)?;

    if row.revoked {
        return Err(AppError::Unauthorized);
    }

    // Load user
    let user = sqlx::query!(
        "SELECT id, email, username, active FROM users WHERE id = $1",
        claims.user_id,
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?
    .ok_or(AppError::Unauthorized)?;

    if !user.active.unwrap_or(false) {
        return Err(AppError::Unauthorized);
    }

    // Rotate: revoke old, issue new
    sqlx::query!(
        "UPDATE refresh_tokens SET revoked = true WHERE id = $1",
        row.id,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let new_access = generate_access_token(
        user.id,
        &user.email,
        user.username.as_deref().unwrap_or(&user.email),
        &state.config.secret_key,
        state.config.jwt_expiration_hours,
    )
    .map_err(|e| AppError::Internal(e))?;

    let (new_refresh, new_jti) = generate_refresh_token(
        user.id,
        &state.config.secret_key,
        state.config.refresh_expiration_days,
    )
    .map_err(|e| AppError::Internal(e))?;

    let now2 = Utc::now().naive_utc();
    let expires_at = (Utc::now() + Duration::days(state.config.refresh_expiration_days)).naive_utc();
    sqlx::query!(
        "INSERT INTO refresh_tokens (jti, user_id, issued_at, expires_at, revoked) VALUES ($1, $2, $3, $4, $5)",
        new_jti,
        user.id,
        now2,
        expires_at,
        false,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    let access_secs = state.config.jwt_expiration_hours * 3600;
    let refresh_secs = state.config.refresh_expiration_days * 86400;
    let secure = state.config.is_production();
    let (cookie_headers, csrf) =
        build_auth_cookies(&new_access, &new_refresh, access_secs, refresh_secs, secure);

    let mut response = Json(json!({ "success": true, "csrf_token": csrf })).into_response();
    response.headers_mut().extend(cookie_headers);
    Ok(response)
}

// ─── GET /api/auth/verify ────────────────────────────────────────────────────

pub async fn verify(user: CurrentUser) -> ApiResult<impl IntoResponse> {
    Ok(Json(json!({
        "user": UserPayload {
            id: user.id,
            email: user.email.clone(),
            username: user.username.clone(),
            is_admin: user.is_admin,
        }
    })))
}

// ─── POST /api/auth/forgot-password ─────────────────────────────────────────

pub async fn forgot_password(
    State(state): State<AppState>,
    Json(body): Json<ForgotPasswordRequest>,
) -> ApiResult<impl IntoResponse> {
    // Always return the same success response to avoid e-mail enumeration.
    let row = sqlx::query!(
        "SELECT id, email, username FROM users WHERE LOWER(email) = LOWER($1)",
        body.email.trim(),
    )
    .fetch_optional(&state.db)
    .await
    .map_err(AppError::Database)?;

    if let Some(user) = row {
        let reset_token = generate_password_reset_token(
            user.id,
            &user.email,
            user.username.as_deref().unwrap_or(&user.email),
            &state.config.secret_key,
        )
        .map_err(|e| AppError::Internal(e))?;

        if let Some(mailer) = &state.mailer {
            let frontend_url = state.config.frontend_url.trim_end_matches('/').to_owned();
            let link = format!("{frontend_url}/reset-password?token={reset_token}");
            let to_email = user.email.clone();
            let mailer = mailer.clone();

            // Fire-and-forget — don't block the response
            tokio::spawn(async move {
                if let Err(e) = send_reset_email(&mailer, &to_email, &link).await {
                    tracing::error!(error = %e, "Failed to send password-reset email");
                }
            });
        } else {
            tracing::warn!(email = %user.email, token = %reset_token, "Mailer not configured — reset link logged only");
        }
    }

    Ok(Json(json!({
        "success": true,
        "message": "If an account with that email exists, a reset link has been sent."
    })))
}

// ─── POST /api/auth/reset-password ──────────────────────────────────────────

pub async fn reset_password(
    State(state): State<AppState>,
    Json(body): Json<ResetPasswordRequest>,
) -> ApiResult<impl IntoResponse> {
    let claims =
        verify_password_reset_token(&body.token, &state.config.secret_key)
            .ok_or_else(|| AppError::BadRequest("Invalid or expired reset token".to_owned()))?;

    // Basic password strength (mirrors Flask)
    validate_password_strength(&body.new_password)?;

    let hash = argon2_hash(&body.new_password)
        .map_err(|e| AppError::Internal(anyhow::anyhow!("Hashing failed: {e}")))?;

    sqlx::query!(
        "UPDATE users SET password = $1 WHERE id = $2",
        hash,
        claims.user_id as i32,
    )
    .execute(&state.db)
    .await
    .map_err(AppError::Database)?;

    Ok(Json(json!({ "success": true, "message": "Password updated" })))
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

fn argon2_verify(encoded: &str, password: &str) -> bool {
    use argon2::{Argon2, PasswordHash, PasswordVerifier};
    PasswordHash::new(encoded)
        .ok()
        .and_then(|hash| Argon2::default().verify_password(password.as_bytes(), &hash).ok())
        .is_some()
}

fn argon2_hash(password: &str) -> Result<String, argon2::password_hash::Error> {
    use argon2::{Argon2, PasswordHasher, password_hash::SaltString};
    let salt = SaltString::generate(&mut rand::thread_rng());
    Ok(Argon2::default()
        .hash_password(password.as_bytes(), &salt)?
        .to_string())
}

fn validate_password_strength(password: &str) -> Result<(), AppError> {
    if password.len() < 12 {
        return Err(AppError::Validation("Password must be at least 12 characters".to_owned()));
    }
    if !password.chars().any(|c| c.is_uppercase()) {
        return Err(AppError::Validation(
            "Password must contain at least one uppercase letter".to_owned(),
        ));
    }
    if !password.chars().any(|c| c.is_lowercase()) {
        return Err(AppError::Validation(
            "Password must contain at least one lowercase letter".to_owned(),
        ));
    }
    if !password.chars().any(|c| c.is_ascii_digit()) {
        return Err(AppError::Validation(
            "Password must contain at least one digit".to_owned(),
        ));
    }
    Ok(())
}

async fn send_reset_email(
    mailer: &lettre::AsyncSmtpTransport<lettre::Tokio1Executor>,
    to: &str,
    link: &str,
) -> anyhow::Result<()> {
    use lettre::{Message, AsyncTransport, message::header::ContentType};

    let body = format!(
        "You requested a password reset for InsureManager.\n\nReset link (valid 1 hour):\n{link}\n\nIf you did not request this, ignore this email."
    );

    let message = Message::builder()
        .to(to.parse()?)
        .from("InsureManager <noreply@insuremanager.app>".parse()?)
        .subject("InsureManager — Password Reset")
        .header(ContentType::TEXT_PLAIN)
        .body(body)?;

    mailer.send(message).await?;
    Ok(())
}
