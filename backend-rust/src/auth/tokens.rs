use chrono::{Duration, Utc};
use jsonwebtoken::{Algorithm, DecodingKey, EncodingKey, Header, Validation, decode, encode};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

/// JWT claims — mirrors the Flask `generate_token` / `generate_refresh_token` payload.
///
/// Payload keys must match exactly so that access tokens issued by Flask are
/// accepted by this service (and vice-versa during the transition period).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Claims {
    /// Unique token ID (UUID v4).  Used for blacklist / revocation checks.
    pub jti: String,
    /// "access" | "refresh" | "password_reset"
    #[serde(rename = "type")]
    pub token_type: String,
    pub user_id: i32,
    pub email: String,
    pub username: String,
    /// Expiry (Unix seconds)
    pub exp: i64,
    /// Issued-at (Unix seconds)
    pub iat: i64,
}

/// Minimal refresh-token claims (no email/username to keep the token small).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RefreshClaims {
    pub jti: String,
    #[serde(rename = "type")]
    pub token_type: String,
    pub user_id: i32,
    pub exp: i64,
    pub iat: i64,
}

// ─── Token generation ────────────────────────────────────────────────────────

pub fn generate_access_token(
    user_id: i32,
    email: &str,
    username: &str,
    secret: &str,
    expiration_hours: i64,
) -> anyhow::Result<String> {
    let now = Utc::now();
    let claims = Claims {
        jti: Uuid::new_v4().to_string(),
        token_type: "access".to_owned(),
        user_id,
        email: email.to_owned(),
        username: username.to_owned(),
        exp: (now + Duration::hours(expiration_hours)).timestamp(),
        iat: now.timestamp(),
    };
    encode(
        &Header::new(Algorithm::HS256),
        &claims,
        &EncodingKey::from_secret(secret.as_bytes()),
    )
    .map_err(|e| anyhow::anyhow!("Token encoding failed: {e}"))
}

pub fn generate_refresh_token(
    user_id: i32,
    secret: &str,
    expiration_days: i64,
) -> anyhow::Result<(String, String)> {
    // Returns (token, jti) — caller must persist jti in the refresh_token table.
    let now = Utc::now();
    let jti = Uuid::new_v4().to_string();
    let claims = RefreshClaims {
        jti: jti.clone(),
        token_type: "refresh".to_owned(),
        user_id,
        exp: (now + Duration::days(expiration_days)).timestamp(),
        iat: now.timestamp(),
    };
    let token = encode(
        &Header::new(Algorithm::HS256),
        &claims,
        &EncodingKey::from_secret(secret.as_bytes()),
    )
    .map_err(|e| anyhow::anyhow!("Refresh token encoding failed: {e}"))?;
    Ok((token, jti))
}

pub fn generate_password_reset_token(
    user_id: i32,
    email: &str,
    username: &str,
    secret: &str,
) -> anyhow::Result<String> {
    let now = Utc::now();
    let claims = Claims {
        jti: Uuid::new_v4().to_string(),
        token_type: "password_reset".to_owned(),
        user_id,
        email: email.to_owned(),
        username: username.to_owned(),
        exp: (now + Duration::hours(1)).timestamp(),
        iat: now.timestamp(),
    };
    encode(
        &Header::new(Algorithm::HS256),
        &claims,
        &EncodingKey::from_secret(secret.as_bytes()),
    )
    .map_err(|e| anyhow::anyhow!("Reset token encoding failed: {e}"))
}

// ─── Token verification ──────────────────────────────────────────────────────

/// Decode and validate an access token.
/// Returns `None` on any failure — caller converts to 401.
pub fn verify_access_token(token: &str, secret: &str) -> Option<Claims> {
    let mut validation = Validation::new(Algorithm::HS256);
    validation.validate_exp = true;

    decode::<Claims>(token, &DecodingKey::from_secret(secret.as_bytes()), &validation)
        .ok()
        .and_then(|data| {
            if data.claims.token_type == "access" {
                Some(data.claims)
            } else {
                None
            }
        })
}

pub fn verify_refresh_token(token: &str, secret: &str) -> Option<RefreshClaims> {
    let mut validation = Validation::new(Algorithm::HS256);
    validation.validate_exp = true;

    decode::<RefreshClaims>(token, &DecodingKey::from_secret(secret.as_bytes()), &validation)
        .ok()
        .and_then(|data| {
            if data.claims.token_type == "refresh" {
                Some(data.claims)
            } else {
                None
            }
        })
}

pub fn verify_password_reset_token(token: &str, secret: &str) -> Option<Claims> {
    let mut validation = Validation::new(Algorithm::HS256);
    validation.validate_exp = true;

    decode::<Claims>(token, &DecodingKey::from_secret(secret.as_bytes()), &validation)
        .ok()
        .and_then(|data| {
            if data.claims.token_type == "password_reset" {
                Some(data.claims)
            } else {
                None
            }
        })
}
