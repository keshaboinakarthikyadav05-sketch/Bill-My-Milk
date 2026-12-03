from datetime import date
import hashlib
import hmac
from io import BytesIO
import openpyxl
from app.jobs.retry_whatsapp import process_due_whatsapp_retries
from tests.conftest import login_and_get_headers


def test_pdf_download_and_all_excel_reports(client, admin_headers, make_staff, make_customer):
    staff, _ = make_staff(full_name="Suresh Staff", username="suresh1")
    cust, cust_pw = make_customer(
        full_name="Meera Nair",
        whatsapp_number="9877777777",
        assigned_staff_id=staff.id,
        morning_enabled=True,
        evening_enabled=True,
    )
    client.post(
        "/api/v1/deliveries",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "delivery_date": "2026-01-15",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1000,
        },
    )
    bill_resp = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": 2026, "month": 1, "finalize": True},
    )
    bill_id = bill_resp.get_json()["data"]["id"]

    # Admin and owning customer can download valid PDF
    pdf_admin = client.get(f"/api/v1/invoices/{bill_id}/download", headers=admin_headers)
    assert pdf_admin.status_code == 200
    assert pdf_admin.mimetype == "application/pdf"
    assert pdf_admin.data.startswith(b"%PDF-")
    assert b"Bill My Milk Invoice" in pdf_admin.data
    assert b"DairyFlow" not in pdf_admin.data

    c_headers, _ = login_and_get_headers(client, "9877777777", cust_pw)
    pdf_cust = client.get(f"/api/v1/invoices/{bill_id}/download", headers=c_headers)
    assert pdf_cust.status_code == 200
    assert pdf_cust.data.startswith(b"%PDF-")

    # All 9 Excel report endpoints generate real readable XLSX workbooks
    report_types = [
        "daily_delivery",
        "morning_delivery",
        "evening_delivery",
        "monthly_consumption",
        "customer_billing",
        "payment_collection",
        "pending_balances",
        "staff_performance",
        "milk_type_totals",
    ]
    for rtype in report_types:
        resp = client.get(
            f"/api/v1/reports/excel?type={rtype}&date=2026-01-15&year=2026&month=1",
            headers=admin_headers,
        )
        assert resp.status_code == 200, rtype
        assert "bill_my_milk_" in resp.headers.get("Content-Disposition", "")
        wb = openpyxl.load_workbook(BytesIO(resp.data))
        assert "Report" in wb.sheetnames
        assert "Bill My Milk" in str(wb["Report"]["A1"].value)

    # Customer cannot export admin Excel reports
    assert (
        client.get("/api/v1/reports/excel?type=customer_billing", headers=c_headers).status_code
        == 403
    )


def test_whatsapp_mock_unconfigured_webhook_and_duplicate_protection(
    app, client, admin_headers, make_customer
):
    cust_opt_in, _ = make_customer(
        full_name="Deepak Joshi", whatsapp_number="9888888881", whatsapp_opt_in=True
    )
    cust_opt_out, _ = make_customer(
        full_name="Ritu Verma", whatsapp_number="9888888882", whatsapp_opt_in=False
    )

    for c in (cust_opt_in, cust_opt_out):
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(c.id),
                "delivery_date": "2026-01-18",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 1000,
            },
        )

    b1 = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust_opt_in.id), "year": 2026, "month": 1, "finalize": True},
    ).get_json()["data"]["id"]
    b2 = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust_opt_out.id), "year": 2026, "month": 1, "finalize": True},
    ).get_json()["data"]["id"]

    # 1. Opt-out customer rejected
    opt_out_resp = client.post(
        "/api/v1/whatsapp/send-invoice", headers=admin_headers, json={"bill_id": b2}
    )
    assert opt_out_resp.status_code == 422

    # 2. Disabled provider does NOT claim sent -> records not_configured
    app.config["WHATSAPP_PROVIDER"] = "disabled"
    unconf_resp = client.post(
        "/api/v1/whatsapp/send-invoice", headers=admin_headers, json={"bill_id": b1}
    )
    assert unconf_resp.status_code == 202
    assert unconf_resp.get_json()["data"]["status"] == "not_configured"

    # 3. Mock provider sends & prevents duplicate sends
    app.config["WHATSAPP_PROVIDER"] = "mock"
    sent_resp = client.post(
        "/api/v1/whatsapp/send-invoice", headers=admin_headers, json={"bill_id": b1}
    )
    assert sent_resp.status_code == 200
    sent_data = sent_resp.get_json()["data"]
    assert sent_data["status"] == "sent"
    wamid = sent_data["provider_message_id"]
    assert wamid.startswith("mock_wamid_")

    dup_resp = client.post(
        "/api/v1/whatsapp/send-invoice", headers=admin_headers, json={"bill_id": b1}
    )
    assert dup_resp.status_code == 409

    # 4. Meta webhook verification & HMAC signature checks
    app.config["META_WHATSAPP_VERIFY_TOKEN"] = "verify_secret_123"
    app.config["META_WHATSAPP_APP_SECRET"] = "app_secret_xyz"

    challenge = client.get(
        "/api/v1/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=verify_secret_123&hub.challenge=CHAL99"
    )
    assert challenge.status_code == 200
    assert challenge.data == b"CHAL99"

    webhook_payload = (
        f'{{"entry":[{{"changes":[{{"value":{{"statuses":[{{"id":"{wamid}","status":"delivered"}}]}}}}]}}]}}'
    ).encode("utf-8")

    # Invalid signature rejected
    bad_sig = client.post(
        "/api/v1/whatsapp/webhook",
        data=webhook_payload,
        content_type="application/json",
        headers={"X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad_sig.status_code == 401

    # Valid signature updates status to delivered
    valid_sig = hmac.new(b"app_secret_xyz", webhook_payload, hashlib.sha256).hexdigest()
    ok_sig = client.post(
        "/api/v1/whatsapp/webhook",
        data=webhook_payload,
        content_type="application/json",
        headers={"X-Hub-Signature-256": f"sha256={valid_sig}"},
    )
    assert ok_sig.status_code == 200
    assert ok_sig.get_json()["data"]["updated_statuses"] == 1

    logs_resp = client.get("/api/v1/whatsapp/logs", headers=admin_headers)
    assert logs_resp.get_json()["data"][0]["status"] == "delivered"

    # Background retry job runs cleanly
    with app.app_context():
        retry_res = process_due_whatsapp_retries()
        assert retry_res["skipped"] is False


def test_pagination_large_customer_list_and_health_check(
    client, admin_headers, make_customer
):
    for i in range(25):
        make_customer(full_name=f"Household {i:02d}", whatsapp_number=f"97000000{i:02d}")

    page1 = client.get("/api/v1/customers?page=1&per_page=10", headers=admin_headers)
    assert page1.status_code == 200
    p1 = page1.get_json()
    assert len(p1["data"]) == 10
    assert p1["meta"]["total"] == 25
    assert p1["meta"]["pages"] == 3
    assert p1["meta"]["has_next"] is True

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.get_json()["data"]["database"] == "healthy"
    assert health.get_json()["data"]["schema_ready"] is True

    openapi = client.get("/api/v1/openapi.json")
    assert openapi.status_code == 200
    assert openapi.get_json()["openapi"] == "3.0.3"


def test_production_config_rejects_sqlite_and_missing_secrets(monkeypatch):
    import pytest
    from config import ProductionConfig

    monkeypatch.setenv("DATABASE_URL", "sqlite:///local.db")
    monkeypatch.setenv("SECRET_KEY", "a" * 64)
    monkeypatch.setenv("JWT_SECRET_KEY", "b" * 64)
    with pytest.raises(RuntimeError, match="SQLite is prohibited"):
        ProductionConfig.validate()

    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db.example.com:5432/bmm")
    monkeypatch.setenv("SECRET_KEY", "replace-with-a-64-char-random-secret-key")
    with pytest.raises(RuntimeError, match="non-placeholder"):
        ProductionConfig.validate()

    monkeypatch.setenv("SECRET_KEY", "a" * 64)
    monkeypatch.setenv("WHATSAPP_PROVIDER", "mock")
    with pytest.raises(RuntimeError, match="mock"):
        ProductionConfig.validate()

    monkeypatch.setenv("WHATSAPP_PROVIDER", "disabled")
    monkeypatch.setenv("STORAGE_BACKEND", "local_private")
    with pytest.raises(RuntimeError, match="ephemeral"):
        ProductionConfig.validate()

    # PostgreSQL-only deployment succeeds WITHOUT S3 env vars
    monkeypatch.delenv("STORAGE_BACKEND", raising=False)
    monkeypatch.delenv("STORAGE_BUCKET", raising=False)
    monkeypatch.delenv("STORAGE_ACCESS_KEY", raising=False)
    monkeypatch.delenv("STORAGE_SECRET_KEY", raising=False)
    monkeypatch.setenv("FRONTEND_URL", "https://billmymilk.vercel.app")
    monkeypatch.setenv("CORS_ORIGINS", "https://billmymilk.vercel.app")
    cfg_pg = ProductionConfig.validate()
    assert cfg_pg["STORAGE_BACKEND"] == "postgres"
    assert cfg_pg["JWT_COOKIE_SECURE"] is True
    assert cfg_pg["JWT_COOKIE_SAMESITE"] == "None"
    assert "https://billmymilk.vercel.app" in cfg_pg["CORS_ORIGINS"]
    assert "https://bill-my-milk-frontend.vercel.app" in cfg_pg["CORS_ORIGINS"]

    # Switching explicitly to S3 still validates S3 credentials
    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    with pytest.raises(RuntimeError, match="STORAGE_BUCKET"):
        ProductionConfig.validate()
    monkeypatch.setenv("STORAGE_BUCKET", "bmm-private")
    monkeypatch.setenv("STORAGE_ACCESS_KEY", "ak")
    monkeypatch.setenv("STORAGE_SECRET_KEY", "sk")
    cfg = ProductionConfig.validate()
    assert cfg["STORAGE_BACKEND"] == "s3"


def test_postgres_invoice_storage_end_to_end_and_security(
    app, client, admin_headers, make_staff, make_customer
):
    import pytest
    import sqlalchemy as sa
    from extensions import db
    from app.models.billing import InvoiceFileRecord, StoredFile
    from app.storage.invoice_storage import PostgresPrivateStorage

    prev_backend = app.config.get("STORAGE_BACKEND")
    app.config["STORAGE_BACKEND"] = "postgres"
    try:
        cust, cust_pw = make_customer(full_name="Anjali Nair", whatsapp_number="9855551111")
        other_cust, other_pw = make_customer(full_name="Other User", whatsapp_number="9855552222")
        staff, staff_pw = make_staff(full_name="Mohan Staff", username="mohan_pg")

        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": "2026-03-04",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 1000,
            },
        )
        bill_resp = client.post(
            "/api/v1/billing/generate",
            headers=admin_headers,
            json={"customer_id": str(cust.id), "year": 2026, "month": 3, "finalize": True},
        )
        assert bill_resp.status_code == 201
        bill_id = bill_resp.get_json()["data"]["id"]

        with app.app_context():
            rec = db.session.scalar(
                sa.select(InvoiceFileRecord).where(InvoiceFileRecord.bill_id == bill_id)
            )
            assert rec is not None
            assert rec.storage_backend == "postgres"
            stored = db.session.scalar(
                sa.select(StoredFile).where(StoredFile.object_key == rec.object_key)
            )
            assert stored is not None
            assert stored.sha256_checksum == rec.sha256_checksum
            assert bytes(stored.content).startswith(b"%PDF-")

        # Owning customer and Admin can download; signed_url falls back cleanly to stream
        dl_admin = client.get(
            f"/api/v1/invoices/{bill_id}/download?mode=signed_url", headers=admin_headers
        )
        assert dl_admin.status_code == 200
        assert dl_admin.mimetype == "application/pdf"
        assert dl_admin.data.startswith(b"%PDF-")

        cust_headers, _ = login_and_get_headers(client, "9855551111", cust_pw)
        assert client.get(f"/api/v1/invoices/{bill_id}/download", headers=cust_headers).status_code == 200

        other_headers, _ = login_and_get_headers(client, "9855552222", other_pw)
        assert client.get(f"/api/v1/invoices/{bill_id}/download", headers=other_headers).status_code == 403

        staff_headers, _ = login_and_get_headers(client, staff.user.username, staff_pw)
        assert client.get(f"/api/v1/invoices/{bill_id}/download", headers=staff_headers).status_code == 403

        # Validation guards: empty, oversize, bad content type, path traversal
        pg_store = PostgresPrivateStorage(max_bytes=128)
        with pytest.raises(ValueError, match="empty"):
            pg_store.put_bytes("invoices/empty.pdf", b"")
        with pytest.raises(ValueError, match="limit"):
            pg_store.put_bytes("invoices/big.pdf", b"x" * 200)
        with pytest.raises(ValueError, match="content type"):
            pg_store.put_bytes("invoices/evil.html", b"<script>1</script>", content_type="text/html")
        with pytest.raises(ValueError, match="Invalid object key"):
            pg_store.put_bytes("../etc/passwd", b"abc")
    finally:
        app.config["STORAGE_BACKEND"] = prev_backend


def test_concurrent_duplicate_delivery_constraint_protection(
    app, admin_user, make_customer
):
    from sqlalchemy.exc import IntegrityError
    from extensions import db
    from app.models.delivery import DailyConsumption
    from decimal import Decimal

    cust, _ = make_customer(full_name="Concurrency Check", whatsapp_number="9899999991")

    with app.app_context():
        d1 = DailyConsumption(
            customer_id=cust.id,
            recorded_by_user_id=admin_user.id,
            delivery_date=date(2026, 1, 22),
            session="morning",
            quantity_ml=1000,
            status="delivered",
            applicable_price_per_litre=Decimal("60.00"),
        )
        db.session.add(d1)
        db.session.commit()

        d2 = DailyConsumption(
            customer_id=cust.id,
            recorded_by_user_id=admin_user.id,
            delivery_date=date(2026, 1, 22),
            session="morning",
            quantity_ml=1500,
            status="delivered",
            applicable_price_per_litre=Decimal("60.00"),
        )
        db.session.add(d2)
        import pytest

        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_meta_whatsapp_template_payload_and_error_classification(
    app, client, admin_headers, make_customer, monkeypatch
):
    cust_ok, _ = make_customer(
        full_name="Lakshmi Devi", whatsapp_number="9844445555", whatsapp_opt_in=True
    )
    client.post(
        "/api/v1/deliveries",
        headers=admin_headers,
        json={
            "customer_id": str(cust_ok.id),
            "delivery_date": "2026-02-05",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1000,
        },
    )
    bill_id = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust_ok.id), "year": 2026, "month": 2, "finalize": True},
    ).get_json()["data"]["id"]

    # Configure Meta Cloud mode (with mocked HTTP transport)
    app.config["WHATSAPP_PROVIDER"] = "meta_cloud"
    app.config["META_WHATSAPP_TOKEN"] = "meta-test-token"
    app.config["META_WHATSAPP_PHONE_NUMBER_ID"] = "1234567890"
    app.config["META_WHATSAPP_DEFAULT_TEMPLATE"] = "bill_my_milk_monthly_invoice"
    app.config["META_WHATSAPP_USE_TEMPLATE"] = True

    captured = {}

    class FakeResp:
        def __init__(self, ok, status_code, body):
            self.ok = ok
            self.status_code = status_code
            self.content = b"1"
            self._body = body

        def json(self):
            return self._body

    def fake_post(url, **kwargs):
        if url.endswith("/media"):
            return FakeResp(True, 200, {"id": "media_id_999"})
        captured["url"] = url
        captured["payload"] = kwargs.get("json")
        return FakeResp(True, 200, {"messages": [{"id": "wamid.template123"}]})

    monkeypatch.setattr("app.services.whatsapp_service.requests.post", fake_post)

    send_resp = client.post(
        "/api/v1/whatsapp/send-invoice", headers=admin_headers, json={"bill_id": bill_id}
    )
    assert send_resp.status_code == 200
    data = send_resp.get_json()["data"]
    assert data["status"] == "sent"
    assert data["provider_message_id"] == "wamid.template123"
    assert captured["payload"]["type"] == "template"
    assert captured["payload"]["to"] == "919844445555"
    assert (
        captured["payload"]["template"]["components"][0]["parameters"][0]["document"]["id"]
        == "media_id_999"
    )

    # Test permanent Meta error prevents infinite retry scheduling
    def fake_permanent_error(url, **kwargs):
        if url.endswith("/media"):
            return FakeResp(True, 200, {"id": "media_id_err"})
        return FakeResp(
            False,
            400,
            {"error": {"code": 131026, "message": "Recipient phone number not registered on WhatsApp"}},
        )

    monkeypatch.setattr("app.services.whatsapp_service.requests.post", fake_permanent_error)
    err_resp = client.post(
        "/api/v1/whatsapp/send-invoice?force=true",
        headers=admin_headers,
        json={"bill_id": bill_id},
    )
    assert err_resp.status_code == 202
    err_data = err_resp.get_json()["data"]
    assert err_data["status"] == "failed"
    assert err_data["error_code"] == "131026"
    assert err_data["next_retry_at"] is None
