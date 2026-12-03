import os
from datetime import date
from decimal import Decimal
import pytest
import sqlalchemy as sa

os.environ.setdefault("FLASK_ENV", "testing")

from app import create_app
from extensions import db, limiter
from app.models.dairy import Customer, MilkType, StaffProfile
from app.services.bootstrap_service import ensure_default_milk_types, ensure_default_settings
from app.services.customer_service import create_customer
from app.services.staff_service import create_staff
from app.utils.passwords import hash_password
from app.models.user import User


@pytest.fixture(scope="session")
def app():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()


@pytest.fixture(autouse=True)
def clean_database(app):
    with app.app_context():
        # Clean all tables in dependency-safe order via TRUNCATE ... CASCADE on PostgreSQL
        table_names = [t.name for t in reversed(db.metadata.sorted_tables)]
        if table_names:
            db.session.execute(
                sa.text(f"TRUNCATE TABLE {', '.join(table_names)} RESTART IDENTITY CASCADE")
            )
            db.session.commit()
        ensure_default_settings()
        ensure_default_milk_types()
        db.session.commit()
        limiter.reset()
        yield
        db.session.rollback()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_user(app):
    user = User(
        username="test_admin",
        display_name="Test Admin",
        role="admin",
        password_hash=hash_password("AdminPass123!"),
        must_change_password=False,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return user


def login_and_get_headers(client, username: str, password: str) -> tuple[dict, dict]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()["data"]
    return {"Authorization": f"Bearer {data['access_token']}"}, data


@pytest.fixture()
def admin_headers(client, admin_user):
    headers, _ = login_and_get_headers(client, "test_admin", "AdminPass123!")
    return headers


@pytest.fixture()
def cow_milk_type(app):
    return db.session.scalar(sa.select(MilkType).where(MilkType.code == "cow"))


@pytest.fixture()
def buffalo_milk_type(app):
    return db.session.scalar(sa.select(MilkType).where(MilkType.code == "buffalo"))


@pytest.fixture()
def make_staff(app, admin_user):
    counter = {"n": 0}

    def _create(
        *,
        full_name: str = "Ramesh Delivery",
        username: str | None = None,
        phone: str | None = None,
        can_record_payments: bool = False,
        require_pw_change: bool = False,
    ) -> tuple[StaffProfile, str]:
        counter["n"] += 1
        idx = counter["n"]
        staff, temp_pw = create_staff(
            {
                "full_name": full_name,
                "username": username or f"staff_{idx}",
                "phone": phone or f"91000000{idx:02d}",
                "assigned_area": f"Sector {idx}",
                "joining_date": date(2026, 1, 1),
                "can_record_payments": can_record_payments,
                "initial_password": f"StaffPass{idx}!",
            },
            actor_user_id=admin_user.id,
        )
        if not require_pw_change:
            staff.user.must_change_password = False
            db.session.commit()
        return staff, temp_pw

    return _create


@pytest.fixture()
def make_customer(app, admin_user, cow_milk_type):
    counter = {"n": 0}

    def _create(
        *,
        full_name: str = "Rahul Kumar",
        whatsapp_number: str | None = None,
        price_per_litre: str = "60.00",
        service_start_date: date = date(2026, 1, 1),
        service_end_date: date | None = None,
        morning_enabled: bool = True,
        evening_enabled: bool = False,
        assigned_staff_id=None,
        whatsapp_opt_in: bool = True,
        opening_balance: str = "0.00",
        require_pw_change: bool = False,
    ) -> tuple[Customer, str]:
        counter["n"] += 1
        idx = counter["n"]
        cust, temp_pw = create_customer(
            {
                "full_name": full_name,
                "whatsapp_number": whatsapp_number or f"98765432{idx:02d}",
                "address": f"House {idx}, Green Park",
                "area": "Green Park",
                "milk_type_id": cow_milk_type.id,
                "price_per_litre": Decimal(price_per_litre),
                "service_start_date": service_start_date,
                "service_end_date": service_end_date,
                "morning_enabled": morning_enabled,
                "evening_enabled": evening_enabled,
                "assigned_staff_id": assigned_staff_id,
                "whatsapp_opt_in": whatsapp_opt_in,
                "opening_balance": Decimal(opening_balance),
            },
            actor_user_id=admin_user.id,
        )
        if not require_pw_change:
            cust.user.must_change_password = False
            db.session.commit()
        return cust, temp_pw

    return _create
