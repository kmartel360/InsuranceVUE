use axum_extra::extract::cookie::{Cookie, SameSite};
use axum::http::HeaderMap;
use rand::Rng;
use time::Duration;

/// Cookie names — must stay in sync with Flask `auth.py`.
pub const ACCESS_TOKEN_COOKIE: &str = "access_token";
pub const REFRESH_TOKEN_COOKIE: &str = "refresh_token";
pub const CSRF_TOKEN_COOKIE: &str = "csrf_token";

/// Generate a random 64-hex-char CSRF token.
pub fn new_csrf_token() -> String {
    let bytes: [u8; 32] = rand::thread_rng().gen();
    hex::encode(bytes)
}

/// Build the three Set-Cookie headers for a successful login / token refresh:
///
/// - `access_token`  — httpOnly, Strict, 1 h (default)
/// - `csrf_token`    — JS-readable (NOT httpOnly), Strict, 1 h  
/// - `refresh_token` — httpOnly, Strict, 30 d, path=/api/auth/refresh
///
/// Returns `(headers, csrf_token_value)`.
pub fn build_auth_cookies(
    access_token: &str,
    refresh_token: &str,
    access_max_secs: i64,
    refresh_max_secs: i64,
    secure: bool,
) -> (HeaderMap, String) {
    let csrf = new_csrf_token();

    let access = Cookie::build((ACCESS_TOKEN_COOKIE, access_token.to_owned()))
        .http_only(true)
        .secure(secure)
        .same_site(SameSite::Strict)
        .max_age(Duration::seconds(access_max_secs))
        .path("/")
        .build();

    let csrf_cookie = Cookie::build((CSRF_TOKEN_COOKIE, csrf.clone()))
        .http_only(false) // intentionally JS-readable
        .secure(secure)
        .same_site(SameSite::Strict)
        .max_age(Duration::seconds(access_max_secs))
        .path("/")
        .build();

    let refresh = Cookie::build((REFRESH_TOKEN_COOKIE, refresh_token.to_owned()))
        .http_only(true)
        .secure(secure)
        .same_site(SameSite::Strict)
        .max_age(Duration::seconds(refresh_max_secs))
        .path("/api/auth/refresh")
        .build();

    let mut headers = HeaderMap::new();
    for cookie in [access, csrf_cookie, refresh] {
        headers.append(
            axum::http::header::SET_COOKIE,
            cookie.to_string().parse().expect("valid cookie header"),
        );
    }

    (headers, csrf)
}

/// Build expired / cleared Set-Cookie headers for logout.
pub fn build_clear_cookies(secure: bool) -> HeaderMap {
    let mut headers = HeaderMap::new();

    for (name, path) in [
        (ACCESS_TOKEN_COOKIE, "/"),
        (CSRF_TOKEN_COOKIE, "/"),
    ] {
        let c = Cookie::build((name, ""))
            .http_only(true)
            .secure(secure)
            .same_site(SameSite::Strict)
            .max_age(Duration::seconds(0))
            .path(path)
            .build();
        headers.append(
            axum::http::header::SET_COOKIE,
            c.to_string().parse().expect("valid cookie header"),
        );
    }

    let rf = Cookie::build((REFRESH_TOKEN_COOKIE, ""))
        .http_only(true)
        .secure(secure)
        .same_site(SameSite::Strict)
        .max_age(Duration::seconds(0))
        .path("/api/auth/refresh")
        .build();
    headers.append(
        axum::http::header::SET_COOKIE,
        rf.to_string().parse().expect("valid cookie header"),
    );

    headers
}
