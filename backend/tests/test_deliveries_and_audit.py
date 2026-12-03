from datetime import date
import sqlalchemy as sa
from extensions import db
from app.models.delivery import DailyConsumption
from tests.conftest import login_and_get_headers


def test_delivery_entries_duplicates_bulk_rollback_and_pending(
    client, admin_headers, make_staff, make_customer
):
    staff, pw = make_staff(full_name="Delivery Boy", username="dboy1")
    cust1, _ = make_customer(
        full_name="Sita Devi",
        whatsapp_number="9833333331",
        assigned_staff_id=staff.id,
        service_start_date=date(2026, 1, 5),
        service_end_date=date(2026, 1, 25),
        morning_enabled=True,
        evening_enabled=False,
    )
    cust2, _ = make_customer(
        full_name="Mohan Lal",
        whatsapp_number="9833333332",
        assigned_staff_id=staff.id,
        service_start_date=date(2026, 1, 1),
        morning_enabled=True,
        evening_enabled=True,
    )

    s_headers, _ = login_and_get_headers(client, "dboy1", pw)

    # Unscheduled evening session is NOT pending for cust1, ONLY cust2
    pend_ev = client.get(
        "/api/v1/deliveries/pending?date=2026-01-10&session=evening",
        headers=s_headers,
    )
    assert pend_ev.status_code == 200
    pend_ids = [c["id"] for c in pend_ev.get_json()["data"]["customers"]]
    assert pend_ids == [str(cust2.id)]

    # Recording evening for cust1 (unscheduled) rejected
    unsched = client.post(
        "/api/v1/deliveries",
        headers=s_headers,
        json={
            "customer_id": str(cust1.id),
            "delivery_date": "2026-01-10",
            "session": "evening",
            "status": "delivered",
            "quantity_ml": 500,
        },
    )
    assert unsched.status_code == 422

    # Service start/end date boundary check
    too_early = client.post(
        "/api/v1/deliveries",
        headers=s_headers,
        json={
            "customer_id": str(cust1.id),
            "delivery_date": "2026-01-04",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1000,
        },
    )
    assert too_early.status_code == 422

    # Valid morning entry with custom quantity (1250 ml)
    ok_m = client.post(
        "/api/v1/deliveries",
        headers=s_headers,
        json={
            "customer_id": str(cust1.id),
            "delivery_date": "2026-01-10",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1250,
        },
    )
    assert ok_m.status_code == 201

    # Duplicate submission rejected with 409 Conflict
    dup_m = client.post(
        "/api/v1/deliveries",
        headers=s_headers,
        json={
            "customer_id": str(cust1.id),
            "delivery_date": "2026-01-10",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1000,
        },
    )
    assert dup_m.status_code == 409

    # Bulk transaction rollback: cust2 is valid, cust1 is duplicate -> NEITHER is saved!
    bulk_fail = client.post(
        "/api/v1/deliveries/bulk",
        headers=s_headers,
        json={
            "delivery_date": "2026-01-10",
            "session": "morning",
            "entries": [
                {"customer_id": str(cust2.id), "status": "delivered", "quantity_ml": 1500},
                {"customer_id": str(cust1.id), "status": "not_taken", "quantity_ml": 0},
            ],
        },
    )
    assert bulk_fail.status_code == 409
    assert (
        db.session.scalar(
            sa.select(DailyConsumption).where(
                DailyConsumption.customer_id == cust2.id,
                DailyConsumption.delivery_date == date(2026, 1, 10),
            )
        )
        is None
    )

    # Valid bulk save with Not Taken (0 ml)
    bulk_ok = client.post(
        "/api/v1/deliveries/bulk",
        headers=s_headers,
        json={
            "delivery_date": "2026-01-11",
            "session": "morning",
            "entries": [
                {"customer_id": str(cust1.id), "status": "not_taken", "quantity_ml": 0},
                {"customer_id": str(cust2.id), "status": "delivered", "quantity_ml": 2500},
            ],
        },
    )
    assert bulk_ok.status_code == 201
    assert bulk_ok.get_json()["data"]["saved_count"] == 2


def test_admin_correction_audit_and_customer_correction_request(
    client, admin_headers, make_customer
):
    cust, cust_pw = make_customer(
        full_name="Anita Sharma", whatsapp_number="9844444444", morning_enabled=True
    )
    rec_resp = client.post(
        "/api/v1/deliveries",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "delivery_date": "2026-01-12",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1000,
        },
    )
    rec_id = rec_resp.get_json()["data"]["id"]

    # Admin corrects entry with mandatory reason
    corr_resp = client.patch(
        f"/api/v1/deliveries/{rec_id}/correct",
        headers=admin_headers,
        json={
            "status": "delivered",
            "quantity_ml": 1500,
            "reason": "Customer requested extra 500ml packet",
        },
    )
    assert corr_resp.status_code == 200
    assert corr_resp.get_json()["data"]["is_corrected"] is True
    assert corr_resp.get_json()["data"]["quantity_ml"] == 1500

    audit_resp = client.get(f"/api/v1/deliveries/{rec_id}/audit", headers=admin_headers)
    assert audit_resp.status_code == 200
    history = audit_resp.get_json()["data"]["history"]
    assert len(history) >= 2
    assert history[0]["before_state"]["quantity_ml"] == 1000
    assert history[0]["after_state"]["quantity_ml"] == 1500

    # Customer submits correction request -> Admin approves
    c_headers, _ = login_and_get_headers(client, "9844444444", cust_pw)
    req_resp = client.post(
        "/api/v1/correction-requests",
        headers=c_headers,
        json={
            "consumption_id": rec_id,
            "requested_date": "2026-01-12",
            "session": "morning",
            "requested_status": "not_taken",
            "requested_quantity_ml": 0,
            "reason": "We were out of town on Jan 12 morning",
        },
    )
    assert req_resp.status_code == 201
    req_id = req_resp.get_json()["data"]["id"]

    rev_resp = client.post(
        f"/api/v1/correction-requests/{req_id}/review",
        headers=admin_headers,
        json={"decision": "approve", "review_notes": "Verified with route staff"},
    )
    assert rev_resp.status_code == 200
    assert rev_resp.get_json()["data"]["status"] == "approved"

    # Confirm consumption row is now not_taken (0 ml)
    updated_rec = db.session.get(DailyConsumption, rec_id)
    assert updated_rec.status == "not_taken"
    assert updated_rec.quantity_ml == 0
