"""Tests for remember_me cookie persistence across login and refresh."""


def _cookie_headers(resp) -> dict[str, str]:
    cookies: dict[str, str] = {}
    for header in resp.headers.get_list("set-cookie"):
        name = header.split("=", 1)[0]
        cookies[name] = header
    return cookies


def test_remember_me_true_sets_persistent_cookies_and_preserves_on_refresh(asgi_client, make_user):
    user = make_user(email="remember@example.com", password="StrongPassword123!")

    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "StrongPassword123!", "remember_me": True},
    )
    assert login_resp.status_code == 200
    cookies = _cookie_headers(login_resp)
    assert "Max-Age=" in cookies["refresh_token"]
    assert "Max-Age=" in cookies["access_token"]

    rt = login_resp.json()["refresh_token"]
    refresh_resp = asgi_client.post("/api/auth/refresh", json={"refresh_token": rt})
    assert refresh_resp.status_code == 200
    refreshed_cookies = _cookie_headers(refresh_resp)
    assert "Max-Age=" in refreshed_cookies["refresh_token"]
    assert "Max-Age=" in refreshed_cookies["access_token"]


def test_remember_me_false_sets_session_cookies_and_keeps_session_only_on_refresh(
    asgi_client, make_user
):
    user = make_user(email="sessiononly@example.com", password="StrongPassword123!")

    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "StrongPassword123!", "remember_me": False},
    )
    assert login_resp.status_code == 200
    cookies = _cookie_headers(login_resp)
    assert "Max-Age=" not in cookies["refresh_token"]
    assert "Max-Age=" not in cookies["access_token"]

    rt = login_resp.json()["refresh_token"]
    refresh_resp = asgi_client.post("/api/auth/refresh", json={"refresh_token": rt})
    assert refresh_resp.status_code == 200
    refreshed_cookies = _cookie_headers(refresh_resp)
    assert "Max-Age=" not in refreshed_cookies["refresh_token"]
    assert "Max-Age=" not in refreshed_cookies["access_token"]
