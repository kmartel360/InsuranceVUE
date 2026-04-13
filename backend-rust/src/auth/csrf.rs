use axum::{
    body::Body,
    extract::Request,
    http::{Method, StatusCode},
    middleware::Next,
    response::Response,
};
use axum_extra::extract::cookie::CookieJar;

use super::cookies::CSRF_TOKEN_COOKIE;

/// Safe HTTP methods that do not need CSRF protection.
const SAFE_METHODS: [Method; 3] = [Method::GET, Method::HEAD, Method::OPTIONS];

/// Tower middleware that enforces the double-submit CSRF pattern:
///
/// 1. Skip safe methods (GET / HEAD / OPTIONS).
/// 2. Read `csrf_token` cookie.
/// 3. Compare to `X-CSRF-Token` request header.
/// 4. Reject with 403 if they don't match.
///
/// Note: Bearer-only clients (mobile / API) never have the CSRF cookie, so they
/// are transparently excluded — the extractor falls back to the Authorization
/// header and no cookie is set.
pub async fn enforce_csrf(request: Request<Body>, next: Next) -> Result<Response, StatusCode> {
    if SAFE_METHODS.contains(request.method()) {
        return Ok(next.run(request).await);
    }

    let jar = CookieJar::from_headers(request.headers());
    let cookie_csrf = jar.get(CSRF_TOKEN_COOKIE).map(|c| c.value().to_owned());

    // If there is no CSRF cookie the request is considered a pure Bearer request
    // (e.g. mobile app / API client) and is allowed through.
    let Some(expected) = cookie_csrf else {
        return Ok(next.run(request).await);
    };

    let header_csrf = request
        .headers()
        .get("X-CSRF-Token")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("");

    if expected.is_empty() || expected != header_csrf {
        tracing::warn!("CSRF token mismatch");
        return Err(StatusCode::FORBIDDEN);
    }

    Ok(next.run(request).await)
}
