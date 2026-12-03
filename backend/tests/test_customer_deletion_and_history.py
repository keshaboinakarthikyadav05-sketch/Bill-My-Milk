from datetime import date
from decimal import Decimal
import sqlalchemy as sa
from extensions import db
from app.models.billing import MonthlyBill, Payment
from app.models.delivery import DailyConsumption
from tests.conftest import login_and_get_headers


def test_safe_customer_soft_deletion_preserves_financial_history_and_restores(
    client, admin_headers, make_staff, make_customer
):
    staff, staff_pw = make_staff(full_name="Mahesh Route", username="mahesh_del")
    cust, cust_pw = make_customer(
        full_name="Anitha Rao",
        whatsapp_number="9811112233",
        assigned_staff_id=staff.id,
        opening_balance=Decimal("100.00"),
        require_pw_change=False,
    )

    # Record a delivery, finalized bill, and partial payment
    del_resp = client.post(
        "/api/v1/deliveries",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "delivery_date": "2026-02-10",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 2000,
        },
    )
    assert del_resp.status_code == 201

    bill_resp = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": 2026, "month": 2, "finalize": True},
    )
    assert bill_resp.status_code == 201
    bill_id = bill_resp.get_json()["data"]["id"]

    pay_resp = client.post(
        "/api/v1/payments",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "amount": "150.00",
            "payment_date": "2026-02-12",
            "payment_method": "upi",
            "reference_id": "UPI12345",
        },
    )
    assert pay_resp.status_code == 201

    # Customer logs in cleanly before archival
    cust_headers, _ = login_and_get_headers(client, "9811112233", cust_pw)
    assert client.get("/api/v1/auth/me", headers=cust_headers).status_code == 200

    # Deletion summary shows exact historical counts
    sum_resp = client.get(
        f"/api/v1/customers/{cust.id}/deletion-summary", headers=admin_headers
    )
    assert sum_resp.status_code == 200
    summary = sum_resp.get_json()["data"]
    assert summary["deliveries_count"] == 1
    assert summary["invoices_count"] == 1
    assert summary["payments_count"] == 1
    # 100 opening + 120 milk charges - 150 paid = 70.00
    assert summary["outstanding_balance"] == "70.00"

    # Soft delete customer
    del_cust_resp = client.delete(
        f"/api/v1/customers/{cust.id}",
        headers=admin_headers,
        json={"reason": "Moved out of town"},
    )
    assert del_cust_resp.status_code == 200
    assert del_cust_resp.get_json()["data"]["customer"]["is_deleted"] is True

    # 1. Existing customer session and future login immediately blocked
    assert client.get("/api/v1/auth/me", headers=cust_headers).status_code == 401
    login_blocked = client.post(
        "/api/v1/auth/login",
        json={"username": "9811112233", "password": cust_pw},
    )
    assert login_blocked.status_code == 403
    assert login_blocked.get_json()["code"] == "ACCOUNT_ARCHIVED"

    # 2. Hidden from active customer lists, staff lists, pending queues, and bulk billing
    active_list = client.get("/api/v1/customers", headers=admin_headers).get_json()["data"]
    assert all(c["id"] != str(cust.id) for c in active_list)
    deleted_list = client.get(
        "/api/v1/customers?status=deleted", headers=admin_headers
    ).get_json()["data"]
    assert len(deleted_list) == 1 and deleted_list[0]["id"] == str(cust.id)

    staff_headers, _ = login_and_get_headers(client, "mahesh_del", staff_pw)
    staff_custs = client.get("/api/v1/customers", headers=staff_headers).get_json()["data"]
    assert len(staff_custs) == 0

    pending = client.get(
        "/api/v1/deliveries/pending?date=2026-02-15&session=morning",
        headers=admin_headers,
    ).get_json()["data"]["customers"]
    assert all(c["id"] != str(cust.id) for c in pending)

    bulk_resp = client.post(
        "/api/v1/billing/generate-bulk",
        headers=admin_headers,
        json={"year": 2026, "month": 3, "finalize": False},
    ).get_json()["data"]
    assert bulk_resp["generated_count"] == 0

    # 3. Historical deliveries, invoices, PDF download, and payments remain 100% preserved
    assert (
        db.session.scalar(
            sa.select(sa.func.count(DailyConsumption.id)).where(
                DailyConsumption.customer_id == cust.id
            )
        )
        == 1
    )
    assert (
        db.session.scalar(
            sa.select(sa.func.count(MonthlyBill.id)).where(MonthlyBill.customer_id == cust.id)
        )
        == 1
    )
    assert (
        db.session.scalar(
            sa.select(sa.func.count(Payment.id)).where(Payment.customer_id == cust.id)
        )
        == 1
    )
    assert (
        client.get(f"/api/v1/invoices/{bill_id}/download", headers=admin_headers).status_code
        == 200
    )

    # 4. Restore customer succeeds
    restore_resp = client.post(
        f"/api/v1/customers/{cust.id}/restore",
        headers=admin_headers,
        json={"reactivate": True},
    )
    assert restore_resp.status_code == 200
    assert restore_resp.get_json()["data"]["is_deleted"] is False
    assert restore_resp.get_json()["data"]["is_active"] is True


def test_customer_monthly_history_missing_vs_not_taken_staff_isolation_and_ledger_dues(
    client, admin_headers, make_staff, make_customer
):
    staff_a, pw_a = make_staff(full_name="Staff A", username="staff_hist_a")
    staff_b, pw_b = make_staff(full_name="Staff B", username="staff_hist_b")

    cust, _ = make_customer(
        full_name="Vikram Patel",
        whatsapp_number="9822223344",
        assigned_staff_id=staff_a.id,
        service_start_date=date(2026, 1, 1),
        price_per_litre=Decimal("60.00"),
        morning_enabled=True,
        evening_enabled=False,
        opening_balance=Decimal("100.00"),
    )

    # January deliveries (2 days delivered * 1L @ 60 = 120.00), finalize bill, pay 140 -> 100 to opening, 40 to Jan bill (80 unpaid!)
    for d_str in ("2026-01-05", "2026-01-06"):
        assert (
            client.post(
                "/api/v1/deliveries",
                headers=admin_headers,
                json={
                    "customer_id": str(cust.id),
                    "delivery_date": d_str,
                    "session": "morning",
                    "status": "delivered",
                    "quantity_ml": 1000,
                },
            ).status_code
            == 201
        )
    assert (
        client.post(
            "/api/v1/billing/generate",
            headers=admin_headers,
            json={"customer_id": str(cust.id), "year": 2026, "month": 1, "finalize": True},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/payments",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "amount": "140.00",
                "payment_date": "2026-01-20",
                "payment_method": "cash",
            },
        ).status_code
        == 201
    )

    # February: day 1 delivered (1500 ml = Rs 90), day 2 Not Taken (0 ml), day 3 left unrecorded (Missing!)
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": "2026-02-01",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 1500,
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": "2026-02-02",
                "session": "morning",
                "status": "not_taken",
                "quantity_ml": 0,
            },
        ).status_code
        == 201
    )

    # Assigned Staff A views February 2026 history
    headers_a, _ = login_and_get_headers(client, "staff_hist_a", pw_a)
    hist_resp = client.get(
        f"/api/v1/customers/{cust.id}/monthly-history?year=2026&month=2",
        headers=headers_a,
    )
    assert hist_resp.status_code == 200
    hist = hist_resp.get_json()["data"]
    assert hist["summary"]["total_litres"] == "1.500"
    assert hist["summary"]["not_taken_count"] == 1
    assert hist["summary"]["missing_sessions_count"] >= 1
    assert hist["days"][0]["morning_state"] == "delivered"
    assert hist["days"][1]["morning_state"] == "not_taken"
    assert hist["days"][2]["morning_state"] == "missing"
    # Evening not scheduled
    assert hist["days"][0]["evening_state"] == "not_scheduled"

    # Accurate Previous Month Dues without double-counting: Jan bill (120) + opening (100) - paid (140) = 80.00
    bal = hist["balance_summary"]
    assert bal["previous_month"]["due_amount"] == "80.00"
    assert bal["total_prior_dues"] == "80.00"

    # Available months endpoint returns Feb & Jan
    avail = client.get(
        f"/api/v1/customers/{cust.id}/available-months", headers=headers_a
    ).get_json()["data"]
    assert any(m["year"] == 2026 and m["month"] == 2 for m in avail)
    assert any(m["year"] == 2026 and m["month"] == 1 for m in avail)

    # Staff A cannot access admin-only invoice-history, payment-history, or audit-history
    assert (
        client.get(f"/api/v1/customers/{cust.id}/invoice-history", headers=headers_a).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/customers/{cust.id}/payment-history", headers=headers_a).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/customers/{cust.id}/audit-history", headers=headers_a).status_code
        == 403
    )

    # Unassigned Staff B gets 403 Forbidden
    headers_b, _ = login_and_get_headers(client, "staff_hist_b", pw_b)
    assert (
        client.get(
            f"/api/v1/customers/{cust.id}/monthly-history?year=2026&month=2",
            headers=headers_b,
        ).status_code
        == 403
    )

    # Admin full history + inline correction + audit history
    admin_hist = client.get(
        f"/api/v1/customers/{cust.id}/monthly-history?year=2026&month=2",
        headers=admin_headers,
    )
    assert admin_hist.status_code == 200
    admin_data = admin_hist.get_json()["data"]
    assert admin_data["summary"]["milk_charges"] == "90.00"
    assert admin_data["balance_summary"]["net_payable"] == "170.00"
    delivery_id = admin_data["days"][0]["morning"]["id"]

    corr_resp = client.patch(
        f"/api/v1/deliveries/{delivery_id}/correct",
        headers=admin_headers,
        json={
            "status": "delivered",
            "quantity_ml": 2000,
            "reason": "Corrected extra 500 ml bottle",
        },
    )
    assert corr_resp.status_code == 200

    audit_resp = client.get(
        f"/api/v1/customers/{cust.id}/audit-history", headers=admin_headers
    )
    assert audit_resp.status_code == 200
    assert any(a["action"] == "delivery.corrected" for a in audit_resp.get_json()["data"])
