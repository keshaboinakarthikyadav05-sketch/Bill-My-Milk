from datetime import date
from decimal import Decimal


def test_effective_dated_pricing_and_midmonth_billing(client, admin_headers, make_customer):
    cust, _ = make_customer(
        full_name="Prakash Verma",
        whatsapp_number="9855555555",
        price_per_litre="60.00",
        service_start_date=date(2025, 12, 1),
        morning_enabled=True,
        evening_enabled=True,
    )

    # Dec 1 - 14 @ 60/L (record 1000 ml morning on Dec 10 and 750 ml evening on Dec 14)
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": "2025-12-10",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 1000,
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
                "delivery_date": "2025-12-14",
                "session": "evening",
                "status": "delivered",
                "quantity_ml": 750,
            },
        ).status_code
        == 201
    )

    # Change price effective Dec 15 -> ₹65/L
    p_resp = client.post(
        f"/api/v1/customers/{cust.id}/prices",
        headers=admin_headers,
        json={
            "price_per_litre": "65.00",
            "effective_from": "2025-12-15",
            "reason": "Winter feed cost increase",
        },
    )
    assert p_resp.status_code == 201

    # Overlapping/contradictory effective date rejected
    bad_p = client.post(
        f"/api/v1/customers/{cust.id}/prices",
        headers=admin_headers,
        json={"price_per_litre": "62.00", "effective_from": "2025-12-12"},
    )
    assert bad_p.status_code == 422

    # Dec 15 delivery uses ₹65/L (750 ml * 65 = 48.75)
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": "2025-12-15",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 750,
            },
        ).status_code
        == 201
    )

    # Dec 16 Not Taken = 0.00
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": "2025-12-16",
                "session": "morning",
                "status": "not_taken",
                "quantity_ml": 0,
            },
        ).status_code
        == 201
    )

    # Expected charges:
    # Dec 10: 1.000 * 60 = 60.00
    # Dec 14: 0.750 * 60 = 45.00
    # Dec 15: 0.750 * 65 = 48.75
    # Dec 16: 0.000 * 65 = 0.00
    # Total = 153.75, 2.500 L
    bill_resp = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": 2025, "month": 12, "finalize": True},
    )
    assert bill_resp.status_code == 201
    bill = bill_resp.get_json()["data"]
    assert Decimal(bill["total_litres"]) == Decimal("2.500")
    assert Decimal(bill["milk_charges"]) == Decimal("153.75")

    # Duplicate invoice prevented
    dup_bill = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": 2025, "month": 12},
    )
    assert dup_bill.status_code == 409

    # Finalized bill cannot be recalculated
    recalc_resp = client.post(
        f"/api/v1/billing/{bill['id']}/recalculate", headers=admin_headers
    )
    assert recalc_resp.status_code == 409


def test_multimonth_balance_carryforward_payments_adjustments_and_revision(
    client, admin_headers, make_customer
):
    cust, _ = make_customer(
        full_name="Kiran Patel",
        whatsapp_number="9866666666",
        price_per_litre="60.00",
        service_start_date=date(2026, 1, 1),
        opening_balance="100.00",
        morning_enabled=True,
    )

    # Jan: 2000 ml -> ₹120.00 + opening ₹100.00 = ₹220.00
    client.post(
        "/api/v1/deliveries",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "delivery_date": "2026-01-10",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 2000,
        },
    )
    jan_bill = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": 2026, "month": 1, "finalize": True},
    ).get_json()["data"]
    assert Decimal(jan_bill["previous_balance"]) == Decimal("100.00")
    assert Decimal(jan_bill["milk_charges"]) == Decimal("120.00")
    assert Decimal(jan_bill["balance_due"]) == Decimal("220.00")

    # Partial payment of ₹150.00 (₹100 clears opening, ₹50 goes to Jan -> ₹70 unpaid on Jan)
    pay1 = client.post(
        "/api/v1/payments",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "amount": "150.00",
            "payment_date": "2026-01-25",
            "payment_method": "upi",
            "reference_id": "UPI123",
        },
    )
    assert pay1.status_code == 201

    jan_after = client.get(f"/api/v1/billing/{jan_bill['id']}", headers=admin_headers).get_json()["data"]
    assert Decimal(jan_after["balance_due"]) == Decimal("70.00")
    # Jan 2026 is past due date, so unpaid partial balance reports overdue
    assert jan_after["payment_status"] == "overdue"

    # Feb: 3000 ml -> ₹180.00; previous_balance must be exactly ₹70.00 -> total ₹250.00
    client.post(
        "/api/v1/deliveries",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "delivery_date": "2026-02-05",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 3000,
        },
    )
    feb_bill = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": 2026, "month": 2, "finalize": True},
    ).get_json()["data"]
    assert Decimal(feb_bill["previous_balance"]) == Decimal("70.00")
    assert Decimal(feb_bill["milk_charges"]) == Decimal("180.00")
    assert Decimal(feb_bill["balance_due"]) == Decimal("250.00")

    # Add adjustment (-₹20 discount) on Feb without changing milk_charges
    adj_resp = client.post(
        f"/api/v1/billing/{feb_bill['id']}/adjust",
        headers=admin_headers,
        json={"amount": "-20.00", "reason": "Spilled milk credit"},
    )
    assert adj_resp.status_code == 200
    feb_adj = adj_resp.get_json()["data"]
    assert Decimal(feb_adj["milk_charges"]) == Decimal("180.00")
    assert Decimal(feb_adj["adjustments_amount"]) == Decimal("-20.00")
    assert Decimal(feb_adj["balance_due"]) == Decimal("230.00")

    # Full settlement payment of ₹230.00 clears both Jan (₹70) and Feb (₹160) -> customer balance 0.00
    pay2 = client.post(
        "/api/v1/payments",
        headers=admin_headers,
        json={
            "customer_id": str(cust.id),
            "amount": "230.00",
            "payment_date": "2026-03-01",
            "payment_method": "cash",
        },
    )
    assert pay2.status_code == 201

    cust_now = client.get(f"/api/v1/customers/{cust.id}", headers=admin_headers).get_json()["data"]
    assert Decimal(cust_now["outstanding_balance"]) == Decimal("0.00")

    # Void pay2 -> balance returns to ₹230.00 cleanly
    pay2_id = pay2.get_json()["data"]["id"]
    assert (
        client.post(
            f"/api/v1/payments/{pay2_id}/void",
            headers=admin_headers,
            json={"reason": "Cheque bounced"},
        ).status_code
        == 200
    )
    cust_voided = client.get(f"/api/v1/customers/{cust.id}", headers=admin_headers).get_json()["data"]
    assert Decimal(cust_voided["outstanding_balance"]) == Decimal("230.00")

    # Revise Jan finalized invoice after adding a missed Jan delivery -> preserves original Jan v1
    client.post(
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
    rev_resp = client.post(
        f"/api/v1/billing/{jan_bill['id']}/revise",
        headers=admin_headers,
        json={"reason": "Included missed Jan 12 delivery", "finalize": True},
    )
    assert rev_resp.status_code == 201
    jan_v2 = rev_resp.get_json()["data"]
    assert jan_v2["version"] == 2
    assert Decimal(jan_v2["milk_charges"]) == Decimal("180.00")

    # Original v1 invoice remains preserved with original ₹120.00 milk charges
    jan_v1_preserved = client.get(
        f"/api/v1/billing/{jan_bill['id']}", headers=admin_headers
    ).get_json()["data"]
    assert jan_v1_preserved["is_current"] is False
    assert Decimal(jan_v1_preserved["milk_charges"]) == Decimal("120.00")


def test_partial_payment_before_due_date_sets_partially_paid(
    client, admin_headers, make_customer
):
    from app.utils.timezone import business_today

    today = business_today()
    start = date(today.year, today.month, 1)
    cust, _ = make_customer(
        full_name="Current Month Cust",
        whatsapp_number="9866666699",
        price_per_litre="60.00",
        service_start_date=start,
        morning_enabled=True,
    )
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "delivery_date": start.isoformat(),
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 2000,
            },
        ).status_code
        == 201
    )
    bill = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust.id), "year": today.year, "month": today.month, "finalize": True},
    ).get_json()["data"]
    assert bill["payment_status"] == "pending"

    assert (
        client.post(
            "/api/v1/payments",
            headers=admin_headers,
            json={
                "customer_id": str(cust.id),
                "amount": "50.00",
                "payment_date": today.isoformat(),
                "payment_method": "upi",
            },
        ).status_code
        == 201
    )
    after = client.get(f"/api/v1/billing/{bill['id']}", headers=admin_headers).get_json()["data"]
    assert Decimal(after["balance_due"]) == Decimal("70.00")
    assert after["payment_status"] == "partially_paid"
