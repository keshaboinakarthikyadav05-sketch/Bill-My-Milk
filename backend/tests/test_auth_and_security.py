import os
import pytest
from app.services.bootstrap_service import bootstrap_initial_admin
from app.utils.passwords import generate_customer_initial_password
from tests.conftest import login_and_get_headers


def test_bootstrap_admin_idempotent_and_forces_password_change(app, client, clean_database):
    # Remove any seeded admin; run bootstrap from env vars
    app.config["ADMIN_INITIAL_NAME"] = "Karthik"
    app.config["ADMIN_INITIAL_USERNAME"] = "Karthik"
    app.config["ADMIN_INITIAL_PASSWORD"] = "TempBoot#2026"

    res1 = bootstrap_initial_admin(strict=True)
    assert res1["created"] is True
    assert res1["username"] == "Karthik"

    # Running bootstrap again does NOT overwrite or create duplicate admin
    res2 = bootstrap_initial_admin(strict=True)
    assert res2["created"] is False
    assert res2["reason"] == "admin_already_exists"

    # Login succeeds with must_change_password=True
    headers, login_data = login_and_get_headers(client, "Karthik", "TempBoot#2026")
    assert login_data["must_change_password"] is True
    assert "password_hash" not in login_data["user"]

    # Protected dashboard blocked until password is changed
    dash_resp = client.get("/api/v1/admin/dashboard", headers=headers)
    assert dash_resp.status_code == 403
    assert dash_resp.get_json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    # Change password works and unlocks full access
    chg_resp = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "TempBoot#2026",
            "new_password": "NewStrongPassword#99",
        },
    )
    assert chg_resp.status_code == 200
    new_token = chg_resp.get_json()["data"]["access_token"]
    new_headers = {"Authorization": f"Bearer {new_token}"}

    # Old token is revoked immediately on password change
    old_me = client.get("/api/v1/auth/me", headers=headers)
    assert old_me.status_code == 401

    # New token accesses dashboard
    ok_dash = client.get("/api/v1/admin/dashboard", headers=new_headers)
    assert ok_dash.status_code == 200
    assert "X-Content-Type-Options" in ok_dash.headers
    assert ok_dash.headers["X-Frame-Options"] == "DENY"


def test_customer_initial_password_business_rule():
    assert generate_customer_initial_password("Rahul Kumar", "9876543210") == "RAHU98"
    assert generate_customer_initial_password("A. B. Rao", "9988776655") == "ABRA99"
    # Fallback to secure random password when <4 ASCII letters or <2 digits
    short_pw = generate_customer_initial_password("Om", "9876543210")
    assert len(short_pw) >= 8 and short_pw != "OM98"


def test_staff_and_customer_login_and_logout_revocation(
    client, make_staff, make_customer
):
    staff, staff_pw = make_staff(require_pw_change=False)
    cust, cust_pw = make_customer(
        full_name="Rahul Kumar", whatsapp_number="9876543210", require_pw_change=False
    )
    assert cust_pw == "RAHU98"

    s_headers, s_data = login_and_get_headers(client, staff.user.username, staff_pw)
    assert s_data["user"]["role"] == "staff"

    c_headers, c_data = login_and_get_headers(client, "9876543210", "RAHU98")
    assert c_data["user"]["role"] == "customer"

    # Logout revokes session token
    logout_resp = client.post("/api/v1/auth/logout", headers=c_headers)
    assert logout_resp.status_code == 200
    me_after = client.get("/api/v1/auth/me", headers=c_headers)
    assert me_after.status_code == 401


def test_invalid_credentials_lockout_and_rate_limiting(app, client, admin_user):
    app.config["LOGIN_MAX_ATTEMPTS"] = 3
    for _ in range(3):
        resp = client.post(
            "/api/v1/auth/login",
            json={"username": "test_admin", "password": "WrongPassword1"},
        )
        assert resp.status_code == 401

    # 4th attempt hits temporary lockout (423)
    locked = client.post(
        "/api/v1/auth/login",
        json={"username": "test_admin", "password": "AdminPass123!"},
    )
    assert locked.status_code == 423
    assert locked.get_json()["code"] == "ACCOUNT_LOCKED"


def test_login_endpoint_rate_limiting(client):
    statuses = []
    for i in range(17):
        r = client.post(
            "/api/v1/auth/login",
            json={"username": f"nonexistent_{i}", "password": "WrongPassword1"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses


def _extract_refresh_cookie(headers_obj) -> str:
    for h in headers_obj.getlist("Set-Cookie"):
        if h.startswith("billmymilk_refresh_token="):
            return h.split(";", 1)[0].split("=", 1)[1]
    raise AssertionError("billmymilk_refresh_token cookie missing")


def test_refresh_token_rotation_grace_window_and_reuse_revocation(
    client, admin_user
):
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "test_admin", "password": "AdminPass123!"},
    )
    assert login_resp.status_code == 200
    csrf_1 = login_resp.get_json()["data"]["csrf_token"]
    cookie_1 = _extract_refresh_cookie(login_resp.headers)

    # First refresh rotates in place smoothly
    ref1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-TOKEN": csrf_1})
    assert ref1.status_code == 200
    d1 = ref1.get_json()["data"]
    assert d1["user"]["username"] == "test_admin"
    csrf_2 = d1["csrf_token"]

    # Immediate concurrent / StrictMode twin retry with previous cookie within 15s grace window succeeds
    client.set_cookie("billmymilk_refresh_token", cookie_1, path="/api/v1/auth")
    grace_retry = client.post("/api/v1/auth/refresh", headers={"X-CSRF-TOKEN": csrf_1})
    assert grace_retry.status_code == 200
    csrf_3 = grace_retry.get_json()["data"]["csrf_token"]

    # Subsequent normal refresh with latest cookie + csrf works
    ref2 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-TOKEN": csrf_3})
    assert ref2.status_code == 200

    # Presenting stale superseded cookie_1 (no longer current OR immediate previous) revokes session
    client.set_cookie("billmymilk_refresh_token", cookie_1, path="/api/v1/auth")
    stale = client.post("/api/v1/auth/refresh", headers={"X-CSRF-TOKEN": csrf_1})
    assert stale.status_code == 401


def test_public_admin_setup_and_admin_self_creation_disabled(
    app, client, clean_database, admin_user, admin_headers
):
    app.config["ADMIN_SETUP_TOKEN"] = "SuperSecretSetupToken#2026"
    st = client.get("/api/v1/auth/admin-setup-status").get_json()["data"]
    assert st["public_setup_available"] is False
    assert st["requires_manager_portal"] is True

    # Public /admin-setup endpoint is permanently disabled under Manager governance
    pub_resp = client.post(
        "/api/v1/auth/admin-setup",
        json={
            "display_name": "Unauthorized Admin",
            "username": "unauth_admin",
            "email": "unauth@example.com",
            "password": "StrongPassword#1",
            "setup_token": "SuperSecretSetupToken#2026",
        },
    )
    assert pub_resp.status_code == 403
    assert pub_resp.get_json()["code"] == "ADMIN_REGISTRATION_DISABLED"

    # Existing admins can read list in Settings, but cannot create or toggle admins
    list_resp = client.get("/api/v1/admin/admins", headers=admin_headers)
    assert list_resp.status_code == 200
    assert len(list_resp.get_json()["data"]) == 1

    create_resp = client.post(
        "/api/v1/admin/admins",
        headers=admin_headers,
        json={
            "display_name": "Co Admin",
            "username": "co_admin",
            "email": "co@example.com",
            "password": "CoAdminPass#2026",
            "require_change_on_login": False,
        },
    )
    assert create_resp.status_code == 403
    assert create_resp.get_json()["code"] == "MANAGER_ONLY"

    toggle_resp = client.post(
        f"/api/v1/admin/admins/{admin_user.id}/toggle-active", headers=admin_headers
    )
    assert toggle_resp.status_code == 403
    assert toggle_resp.get_json()["code"] == "MANAGER_ONLY"


def test_production_cors_cookies_and_multi_role_login(
    app, monkeypatch
):
    from app import create_app
    from app.models.user import User
    from app.utils.passwords import hash_password
    from extensions import db

    test_db_uri = app.config["SQLALCHEMY_DATABASE_URI"]
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", test_db_uri)
    monkeypatch.setenv("SECRET_KEY", "x" * 64)
    monkeypatch.setenv("JWT_SECRET_KEY", "y" * 64)
    monkeypatch.delenv("STORAGE_BACKEND", raising=False)
    monkeypatch.delenv("STORAGE_BUCKET", raising=False)
    monkeypatch.delenv("STORAGE_ACCESS_KEY", raising=False)
    monkeypatch.delenv("STORAGE_SECRET_KEY", raising=False)
    monkeypatch.setenv("WHATSAPP_PROVIDER", "disabled")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("FRONTEND_URL", raising=False)

    prod_app = create_app("production")
    vercel_origin = "https://bill-my-milk-frontend.vercel.app"
    assert prod_app.config["STORAGE_BACKEND"] == "postgres"
    assert vercel_origin in prod_app.config["CORS_ORIGINS"]
    assert prod_app.config["JWT_COOKIE_SECURE"] is True
    assert prod_app.config["JWT_COOKIE_SAMESITE"] == "None"

    with prod_app.app_context():
        for uname, role in [
            ("prod_manager", "manager"),
            ("prod_admin", "admin"),
            ("prod_staff", "staff"),
            ("prod_cust", "customer"),
        ]:
            u = User(
                username=uname,
                display_name=uname,
                email=f"{uname}@billmymilk.com",
                role=role,
                password_hash=hash_password("ProdPass123!"),
                must_change_password=False,
                is_active=True,
            )
            db.session.add(u)
        db.session.commit()

    prod_client = prod_app.test_client()

    try:
        # 1. Preflight CORS checks for standard and manager login endpoints
        for route in ("/api/v1/auth/login", "/api/v1/auth/manager/login", "/api/v1/auth/refresh"):
            preflight = prod_client.options(
                route,
                headers={
                    "Origin": vercel_origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type, Authorization, X-CSRF-TOKEN",
                },
            )
            assert preflight.status_code in (200, 204)
            assert preflight.headers.get("Access-Control-Allow-Origin") == vercel_origin
            assert preflight.headers.get("Access-Control-Allow-Credentials") == "true"

        # 2. Invalid credentials return clean JSON 401 with CORS headers
        bad_login = prod_client.post(
            "/api/v1/auth/login",
            headers={"Origin": vercel_origin},
            json={"username": "prod_admin", "password": "WrongPassword9", "portal": "standard"},
        )
        assert bad_login.status_code == 401
        assert bad_login.headers.get("Access-Control-Allow-Origin") == vercel_origin
        assert bad_login.headers.get("Access-Control-Allow-Credentials") == "true"
        assert bad_login.get_json()["code"] == "INVALID_CREDENTIALS"

        # 3. Valid Admin, Staff, Customer logins + Secure SameSite=None refresh cookie + refresh
        for uname, expected_role in [
            ("prod_admin", "admin"),
            ("prod_staff", "staff"),
            ("prod_cust", "customer"),
        ]:
            c = prod_app.test_client()
            resp = c.post(
                "/api/v1/auth/login",
                headers={"Origin": vercel_origin},
                json={"username": uname, "password": "ProdPass123!", "portal": "standard"},
            )
            assert resp.status_code == 200
            assert resp.headers.get("Access-Control-Allow-Origin") == vercel_origin
            assert resp.headers.get("Access-Control-Allow-Credentials") == "true"
            cookies = [
                h for h in resp.headers.getlist("Set-Cookie")
                if h.startswith("billmymilk_refresh_token=")
            ]
            assert len(cookies) == 1
            assert "HttpOnly" in cookies[0]
            assert "Secure" in cookies[0]
            assert "SameSite=None" in cookies[0]

            body = resp.get_json()["data"]
            assert body["user"]["role"] == expected_role
            ref = c.post(
                "/api/v1/auth/refresh",
                headers={
                    "Origin": vercel_origin,
                    "X-CSRF-TOKEN": body["csrf_token"],
                },
            )
            assert ref.status_code == 200
            assert ref.get_json()["data"]["user"]["role"] == expected_role

        # 4. Manager login works on /api/v1/auth/manager/login with Secure SameSite=None cookie
        mc = prod_app.test_client()
        mgr_resp = mc.post(
            "/api/v1/auth/manager/login",
            headers={"Origin": vercel_origin},
            json={"username": "prod_manager@billmymilk.com", "password": "ProdPass123!", "portal": "manager"},
        )
        assert mgr_resp.status_code == 200
        assert mgr_resp.headers.get("Access-Control-Allow-Origin") == vercel_origin
        assert mgr_resp.get_json()["data"]["user"]["role"] == "manager"
    finally:
        with prod_app.app_context():
            db.session.remove()
            db.engine.dispose()
