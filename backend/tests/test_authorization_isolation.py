from datetime import date
from tests.conftest import login_and_get_headers


def test_staff_and_customer_data_isolation(
    client, admin_headers, make_staff, make_customer
):
    staff_a, pw_a = make_staff(full_name="Staff A", username="staff_a", phone="9111111111")
    staff_b, pw_b = make_staff(full_name="Staff B", username="staff_b", phone="9222222222")

    cust_a, cust_a_pw = make_customer(
        full_name="Customer Alpha",
        whatsapp_number="9811111111",
        assigned_staff_id=staff_a.id,
        morning_enabled=True,
    )
    cust_b, cust_b_pw = make_customer(
        full_name="Customer Beta",
        whatsapp_number="9822222222",
        assigned_staff_id=staff_b.id,
        morning_enabled=True,
    )

    headers_a, _ = login_and_get_headers(client, "staff_a", pw_a)
    headers_cust_a, _ = login_and_get_headers(client, "9811111111", cust_a_pw)

    # Staff A lists customers -> sees ONLY Customer Alpha
    list_resp = client.get("/api/v1/customers", headers=headers_a)
    assert list_resp.status_code == 200
    returned_ids = [c["id"] for c in list_resp.get_json()["data"]]
    assert str(cust_a.id) in returned_ids
    assert str(cust_b.id) not in returned_ids

    # Staff A cannot view Customer Beta
    unassigned_get = client.get(f"/api/v1/customers/{cust_b.id}", headers=headers_a)
    assert unassigned_get.status_code == 403

    # Staff A cannot record delivery for Customer Beta
    unassigned_del = client.post(
        "/api/v1/deliveries",
        headers=headers_a,
        json={
            "customer_id": str(cust_b.id),
            "delivery_date": "2026-01-10",
            "session": "morning",
            "status": "delivered",
            "quantity_ml": 1000,
        },
    )
    assert unassigned_del.status_code == 403

    # Staff A cannot change milk prices
    price_attempt = client.post(
        f"/api/v1/customers/{cust_a.id}/prices",
        headers=headers_a,
        json={"price_per_litre": "80.00", "effective_from": "2026-02-01"},
    )
    assert price_attempt.status_code == 403

    # Staff A cannot record payments without explicit admin authorization
    pay_attempt = client.post(
        "/api/v1/payments",
        headers=headers_a,
        json={
            "customer_id": str(cust_a.id),
            "amount": "500.00",
            "payment_date": "2026-01-15",
            "payment_method": "cash",
        },
    )
    assert pay_attempt.status_code == 403

    # Admin records delivery + finalized bill for Customer B
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=admin_headers,
            json={
                "customer_id": str(cust_b.id),
                "delivery_date": "2026-01-10",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 2000,
            },
        ).status_code
        == 201
    )
    bill_b_resp = client.post(
        "/api/v1/billing/generate",
        headers=admin_headers,
        json={"customer_id": str(cust_b.id), "year": 2026, "month": 1, "finalize": True},
    )
    assert bill_b_resp.status_code == 201
    bill_b_id = bill_b_resp.get_json()["data"]["id"]

    # Staff A cannot finalize bills
    assert (
        client.post(f"/api/v1/billing/{bill_b_id}/finalize", headers=headers_a).status_code
        == 403
    )

    # Staff A cannot download invoice PDFs
    assert (
        client.get(f"/api/v1/invoices/{bill_b_id}/download", headers=headers_a).status_code
        == 403
    )

    # Customer Alpha CANNOT view or download Customer Beta's bill or price history
    assert client.get(f"/api/v1/billing/{bill_b_id}", headers=headers_cust_a).status_code == 403
    assert (
        client.get(
            f"/api/v1/invoices/{bill_b_id}/download", headers=headers_cust_a
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/customers/{cust_b.id}/prices", headers=headers_cust_a
        ).status_code
        == 403
    )

    # Customer Alpha CANNOT directly record or edit deliveries
    assert (
        client.post(
            "/api/v1/deliveries",
            headers=headers_cust_a,
            json={
                "customer_id": str(cust_a.id),
                "delivery_date": "2026-01-10",
                "session": "morning",
                "status": "delivered",
                "quantity_ml": 1000,
            },
        ).status_code
        == 403
    )


def test_authorized_staff_can_record_payment_for_assigned_customer_only(
    client, make_staff, make_customer
):
    staff_pay, pw = make_staff(
        full_name="Pay Staff",
        username="pay_staff",
        phone="9333333333",
        can_record_payments=True,
    )
    cust_assigned, _ = make_customer(
        full_name="Assigned Cust", whatsapp_number="9833333339", assigned_staff_id=staff_pay.id
    )
    cust_other, _ = make_customer(
        full_name="Unassigned Cust", whatsapp_number="9833333338"
    )

    headers, _ = login_and_get_headers(client, "pay_staff", pw)

    ok = client.post(
        "/api/v1/payments",
        headers=headers,
        json={
            "customer_id": str(cust_assigned.id),
            "amount": "250.00",
            "payment_date": "2026-01-20",
            "payment_method": "cash",
        },
    )
    assert ok.status_code == 201

    forbidden = client.post(
        "/api/v1/payments",
        headers=headers,
        json={
            "customer_id": str(cust_other.id),
            "amount": "250.00",
            "payment_date": "2026-01-20",
            "payment_method": "cash",
        },
    )
    assert forbidden.status_code == 403
