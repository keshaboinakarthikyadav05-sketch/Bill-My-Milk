import sqlalchemy as sa
from extensions import db
from app.models.user import ManagerActivityLog, User
from app.services.bootstrap_service import bootstrap_initial_manager


def _bootstrap_test_manager(app, password: str = "BootstrapMgr#9908"):
    app.config["MANAGER_INITIAL_NAME"] = "Bill My Milk Manager"
    app.config["MANAGER_INITIAL_USERNAME"] = "Dairy@gmail.com"
    app.config["MANAGER_INITIAL_EMAIL"] = "Dairy@gmail.com"
    app.config["MANAGER_INITIAL_PASSWORD"] = password
    return bootstrap_initial_manager(strict=True)


def _login_manager_and_change_password(
    client, identifier: str = "Dairy@gmail.com", initial_pw: str = "BootstrapMgr#9908"
):
    login_resp = client.post(
        "/api/v1/auth/manager/login",
        json={"username": identifier, "password": initial_pw},
    )
    assert login_resp.status_code == 200, login_resp.get_json()
    d = login_resp.get_json()["data"]
    assert d["user"]["role"] == "manager"
    assert d["user"]["must_change_password"] is True
    headers = {"Authorization": f"Bearer {d['access_token']}"}

    # First-login password change is strictly enforced before Manager Portal access
    blocked = client.get("/api/v1/manager/dashboard", headers=headers)
    assert blocked.status_code == 403
    assert blocked.get_json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    # Update initial password
    new_pw = "RotatedMgrPass#2026"
    chg = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": initial_pw, "new_password": new_pw},
    )
    assert chg.status_code == 200
    assert chg.get_json()["data"]["must_change_password"] is False

    # Re-login with rotated password
    relogin = client.post(
        "/api/v1/auth/manager/login",
        json={"username": identifier, "password": new_pw},
    )
    assert relogin.status_code == 200
    d2 = relogin.get_json()["data"]
    assert d2["user"]["must_change_password"] is False
    return {"Authorization": f"Bearer {d2['access_token']}"}, d2


def test_manager_bootstrap_idempotency_and_password_security(app):
    res1 = _bootstrap_test_manager(app)
    assert res1["created"] is True

    manager = db.session.scalar(sa.select(User).where(User.role == "manager"))
    assert manager is not None
    assert manager.role == "manager"
    assert manager.username == "Dairy@gmail.com"
    assert manager.email == "dairy@gmail.com"
    assert manager.must_change_password is True
    assert manager.password_hash != "BootstrapMgr#9908"

    # Second run must NOT duplicate Manager accounts
    res2 = _bootstrap_test_manager(app)
    assert res2["created"] is False
    count = db.session.scalar(
        sa.select(sa.func.count(User.id)).where(User.role == "manager")
    )
    assert count == 1


def test_portal_login_separation_and_session_persistence(
    app, client, admin_user, make_staff, make_customer
):
    _bootstrap_test_manager(app)
    staff, staff_pw = make_staff(full_name="Arun Staff", username="arun_staff")
    cust, cust_pw = make_customer(full_name="Priya Devi", whatsapp_number="9811112222")

    # Non-managers rejected from Manager Login portal
    for uname, pw in [
        ("test_admin", "AdminPass123!"),
        (staff.user.username, staff_pw),
        (cust.user.username, cust_pw),
    ]:
        r = client.post(
            "/api/v1/auth/manager/login",
            json={"username": uname, "password": pw},
        )
        assert r.status_code == 403
        assert r.get_json()["code"] == "FORBIDDEN"

    # Manager rejected from standard /login portal
    std_mgr = client.post(
        "/api/v1/auth/login",
        json={
            "username": "Dairy@gmail.com",
            "password": "BootstrapMgr#9908",
            "portal": "standard",
        },
    )
    assert std_mgr.status_code == 403
    assert std_mgr.get_json()["code"] == "MANAGER_PORTAL_REQUIRED"

    # Complete Manager login + password rotation + refresh persistence
    mgr_headers, mgr_data = _login_manager_and_change_password(client)
    csrf = mgr_data["csrf_token"]
    ref = client.post("/api/v1/auth/refresh", headers={"X-CSRF-TOKEN": csrf})
    assert ref.status_code == 200
    assert ref.get_json()["data"]["user"]["role"] == "manager"

    # Recovery request logs audit event cleanly without leaking any secret
    rec = client.post(
        "/api/v1/auth/manager/recovery-request",
        json={"identifier": "Dairy@gmail.com"},
    )
    assert rec.status_code == 200
    assert "reset-manager-password" in rec.get_json()["message"]
    rec_logs = db.session.scalars(
        sa.select(ManagerActivityLog).where(
            ManagerActivityLog.action == "manager_recovery_requested"
        )
    ).all()
    assert len(rec_logs) == 1
    assert mgr_headers  # Manager token valid


def test_manager_admin_provisioning_lifecycle_validation_and_login(app, client):
    _bootstrap_test_manager(app)
    mgr_headers, _ = _login_manager_and_change_password(client)

    # Validation checks: mismatched password rejected (422)
    mismatch = client.post(
        "/api/v1/manager/admins",
        headers=mgr_headers,
        json={
            "full_name": "Mismatch Admin",
            "email": "mismatch@billmymilk.com",
            "username": "mismatch_adm",
            "mobile_number": "9876543210",
            "password": "AdminPass#2026",
            "confirm_password": "DifferentPass#2026",
        },
    )
    assert mismatch.status_code == 422

    # Valid Admin creation by Manager
    create_resp = client.post(
        "/api/v1/manager/admins",
        headers=mgr_headers,
        json={
            "full_name": "Kiran Rao",
            "email": "kiran@billmymilk.com",
            "username": "kiran_admin",
            "mobile_number": "9876501234",
            "password": "KiranAdmin#2026",
            "confirm_password": "KiranAdmin#2026",
            "is_active": True,
            "require_change_on_login": False,
        },
    )
    assert create_resp.status_code == 201
    admin_payload = create_resp.get_json()["data"]["admin"]
    admin_id = admin_payload["id"]
    assert admin_payload["role"] == "admin"
    assert admin_payload["email"] == "kiran@billmymilk.com"
    assert admin_payload["mobile_number"] == "9876501234"
    assert admin_payload["created_by"] is not None
    assert "password_hash" not in admin_payload
    assert "password" not in admin_payload

    # Duplicate email and duplicate username rejected with 409
    dup_email = client.post(
        "/api/v1/manager/admins",
        headers=mgr_headers,
        json={
            "full_name": "Other Admin",
            "email": "KIRAN@billmymilk.com",
            "username": "other_admin",
            "mobile_number": "9876509999",
            "password": "OtherAdmin#2026",
            "confirm_password": "OtherAdmin#2026",
        },
    )
    assert dup_email.status_code == 409

    dup_user = client.post(
        "/api/v1/manager/admins",
        headers=mgr_headers,
        json={
            "full_name": "Other Admin",
            "email": "other@billmymilk.com",
            "username": "KIRAN_ADMIN",
            "mobile_number": "9876509999",
            "password": "OtherAdmin#2026",
            "confirm_password": "OtherAdmin#2026",
        },
    )
    assert dup_user.status_code == 409

    # Created Admin can log in using email on standard portal and access Admin Dashboard
    adm_login = client.post(
        "/api/v1/auth/login",
        json={
            "username": "kiran@billmymilk.com",
            "password": "KiranAdmin#2026",
            "portal": "standard",
        },
    )
    assert adm_login.status_code == 200
    adm_data = adm_login.get_json()["data"]
    adm_headers = {"Authorization": f"Bearer {adm_data['access_token']}"}
    assert client.get("/api/v1/admin/dashboard", headers=adm_headers).status_code == 200

    # Deactivating Admin revokes existing sessions and blocks login
    deact = client.post(
        f"/api/v1/manager/admins/{admin_id}/deactivate", headers=mgr_headers
    )
    assert deact.status_code == 200
    assert deact.get_json()["data"]["is_active"] is False

    assert client.get("/api/v1/auth/me", headers=adm_headers).status_code == 401
    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"username": "kiran_admin", "password": "KiranAdmin#2026"},
    )
    assert blocked_login.status_code == 403

    # Reactivating allows login again; reset password issues temp password + forces rotation
    act = client.post(
        f"/api/v1/manager/admins/{admin_id}/activate", headers=mgr_headers
    )
    assert act.status_code == 200
    assert act.get_json()["data"]["is_active"] is True

    rst = client.post(
        f"/api/v1/manager/admins/{admin_id}/reset-password",
        headers=mgr_headers,
        json={"require_change_on_login": True},
    )
    assert rst.status_code == 200
    temp_pw = rst.get_json()["data"]["temporary_password"]
    assert len(temp_pw) >= 8

    relogin = client.post(
        "/api/v1/auth/login",
        json={"username": "kiran_admin", "password": temp_pw},
    )
    assert relogin.status_code == 200
    assert relogin.get_json()["data"]["user"]["must_change_password"] is True

    # Manager Dashboard & Activity Log reflect counts + actions
    dash = client.get("/api/v1/manager/dashboard", headers=mgr_headers).get_json()["data"]
    assert dash["stats"]["total_admins"] == 1
    assert dash["stats"]["active_admins"] == 1
    assert dash["stats"]["inactive_admins"] == 0
    actions = {a["action"] for a in dash["recent_activities"]}
    assert {"admin_created", "admin_deactivated", "admin_activated", "admin_password_reset"} <= actions


def test_strict_manager_and_dairy_role_isolation(
    app, client, admin_headers, make_staff, make_customer
):
    _bootstrap_test_manager(app)
    mgr_headers, _ = _login_manager_and_change_password(client)

    staff, staff_pw = make_staff(full_name="Vijay Staff", username="vijay_staff")
    cust, cust_pw = make_customer(full_name="Anita Customer", whatsapp_number="9822223333")
    staff_token = client.post(
        "/api/v1/auth/login", json={"username": staff.user.username, "password": staff_pw}
    ).get_json()["data"]["access_token"]
    cust_token = client.post(
        "/api/v1/auth/login", json={"username": cust.user.username, "password": cust_pw}
    ).get_json()["data"]["access_token"]
    staff_headers = {"Authorization": f"Bearer {staff_token}"}
    cust_headers = {"Authorization": f"Bearer {cust_token}"}

    # Manager MUST be rejected (403) from ALL dairy business, financial, and operational endpoints
    forbidden_for_manager = [
        ("GET", "/api/v1/admin/dashboard"),
        ("GET", "/api/v1/admin/admins"),
        ("GET", "/api/v1/admin/audit-logs"),
        ("GET", "/api/v1/customers"),
        ("GET", "/api/v1/staff"),
        ("GET", "/api/v1/deliveries"),
        ("GET", "/api/v1/billing"),
        ("GET", "/api/v1/payments"),
        ("GET", "/api/v1/reports/excel?type=daily_delivery"),
        ("GET", "/api/v1/whatsapp/status"),
        ("GET", "/api/v1/settings"),
        ("GET", "/api/v1/milk-types"),
        ("GET", "/api/v1/staff-portal/dashboard"),
        ("GET", "/api/v1/customer-portal/dashboard"),
        ("GET", "/api/v1/correction-requests"),
    ]
    for method, path in forbidden_for_manager:
        resp = client.open(path, method=method, headers=mgr_headers)
        assert resp.status_code == 403, f"Expected 403 for manager on {method} {path}, got {resp.status_code}"

    # Admin, Staff, Customer rejected (403) and Anonymous rejected (401) on Manager Portal
    for path in ["/api/v1/manager/dashboard", "/api/v1/manager/admins", "/api/v1/manager/activity-logs"]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers=admin_headers).status_code == 403
        assert client.get(path, headers=staff_headers).status_code == 403
        assert client.get(path, headers=cust_headers).status_code == 403
