from datetime import date, timedelta
import uuid
import sqlalchemy as sa
from extensions import db
from app.models.dairy import Customer, StaffAssignment, StaffProfile
from app.models.delivery import DailyConsumption
from app.models.user import User, UserSession
from app.services.audit_service import record_audit_log
from app.utils.passwords import (
    generate_secure_temp_password,
    hash_password,
    validate_password_strength,
)
from app.utils.timezone import business_today, utc_now
from app.utils.validators import is_valid_phone, normalize_phone


def create_staff(payload: dict, actor_user_id: uuid.UUID) -> tuple[StaffProfile, str]:
    username = payload["username"].strip()
    phone = normalize_phone(payload["phone"])
    if not is_valid_phone(phone):
        raise ValueError("Staff phone number must contain 10 to 15 digits.")

    dup_user = db.session.scalar(
        sa.select(User).where(sa.func.lower(User.username) == username.lower())
    )
    if dup_user is not None:
        raise ValueError("Username is already in use.")

    dup_phone = db.session.scalar(
        sa.select(StaffProfile).where(StaffProfile.phone == phone)
    )
    if dup_phone is not None:
        raise ValueError("A staff member with this phone number already exists.")

    initial_password = payload.get("initial_password")
    if initial_password:
        valid, err = validate_password_strength(initial_password)
        if not valid:
            raise ValueError(err or "Invalid initial password.")
        temp_password = initial_password
    else:
        temp_password = generate_secure_temp_password(10)

    user = User(
        username=username,
        display_name=payload["full_name"].strip(),
        role="staff",
        password_hash=hash_password(temp_password),
        must_change_password=True,
        is_active=payload.get("is_active", True),
    )
    db.session.add(user)
    db.session.flush()

    staff = StaffProfile(
        user_id=user.id,
        full_name=payload["full_name"].strip(),
        phone=phone,
        address=(payload.get("address") or "").strip() or None,
        assigned_area=(payload.get("assigned_area") or "").strip() or None,
        joining_date=payload["joining_date"],
        is_active=payload.get("is_active", True),
        can_record_payments=payload.get("can_record_payments", False),
    )
    db.session.add(staff)
    db.session.flush()

    record_audit_log(
        action="staff.created",
        entity_type="staff_profile",
        entity_id=str(staff.id),
        actor_user_id=actor_user_id,
        after_state={
            "username": user.username,
            "full_name": staff.full_name,
            "phone": staff.phone,
            "assigned_area": staff.assigned_area,
            "can_record_payments": staff.can_record_payments,
        },
    )
    db.session.commit()
    return staff, temp_password


def update_staff(
    staff: StaffProfile, payload: dict, actor_user_id: uuid.UUID
) -> StaffProfile:
    before = staff.to_dict()

    if "phone" in payload:
        phone = normalize_phone(payload["phone"])
        if not is_valid_phone(phone):
            raise ValueError("Staff phone number must contain 10 to 15 digits.")
        if phone != staff.phone:
            dup = db.session.scalar(
                sa.select(StaffProfile).where(
                    StaffProfile.phone == phone, StaffProfile.id != staff.id
                )
            )
            if dup is not None:
                raise ValueError("Another staff member already uses this phone number.")
            staff.phone = phone

    if "full_name" in payload:
        staff.full_name = payload["full_name"].strip()
        if staff.user:
            staff.user.display_name = staff.full_name
    if "address" in payload:
        staff.address = (payload.get("address") or "").strip() or None
    if "assigned_area" in payload:
        staff.assigned_area = (payload.get("assigned_area") or "").strip() or None
    if "joining_date" in payload:
        staff.joining_date = payload["joining_date"]
    if "can_record_payments" in payload:
        staff.can_record_payments = payload["can_record_payments"]
    if "is_active" in payload:
        staff.is_active = payload["is_active"]
        if staff.user:
            staff.user.is_active = payload["is_active"]
            if not payload["is_active"]:
                db.session.execute(
                    sa.update(UserSession)
                    .where(
                        UserSession.user_id == staff.user.id,
                        UserSession.revoked_at.is_(None),
                    )
                    .values(revoked_at=utc_now())
                )

    record_audit_log(
        action="staff.updated",
        entity_type="staff_profile",
        entity_id=str(staff.id),
        actor_user_id=actor_user_id,
        before_state=before,
        after_state=staff.to_dict(),
    )
    db.session.commit()
    return staff


def assign_customers_to_staff(
    staff: StaffProfile,
    customer_ids: list[uuid.UUID],
    actor_user_id: uuid.UUID,
    effective_from: date | None = None,
    notes: str | None = None,
) -> list[StaffAssignment]:
    if not staff.is_active:
        raise ValueError("Cannot assign customers to an inactive staff member.")

    eff_date = effective_from or business_today()
    created_assignments: list[StaffAssignment] = []

    for cid in customer_ids:
        customer = db.session.get(Customer, cid)
        if customer is None or customer.is_deleted:
            raise ValueError(f"Customer {cid} not found or is archived.")

        current = db.session.scalar(
            sa.select(StaffAssignment).where(
                StaffAssignment.customer_id == cid,
                StaffAssignment.is_active.is_(True),
            )
        )
        previous_staff_id = None
        if current is not None:
            if current.staff_id == staff.id:
                created_assignments.append(current)
                continue
            previous_staff_id = str(current.staff_id)
            current.is_active = False
            current.effective_to = max(current.effective_from, eff_date - timedelta(days=1))

        db.session.flush()
        new_assignment = StaffAssignment(
            customer_id=cid,
            staff_id=staff.id,
            assigned_by_user_id=actor_user_id,
            effective_from=eff_date,
            is_active=True,
            notes=notes,
        )
        db.session.add(new_assignment)
        db.session.flush()
        created_assignments.append(new_assignment)

        record_audit_log(
            action="staff.customer_assigned",
            entity_type="staff_assignment",
            entity_id=str(new_assignment.id),
            actor_user_id=actor_user_id,
            reason=notes,
            before_state={"customer_id": str(cid), "staff_id": previous_staff_id},
            after_state={"customer_id": str(cid), "staff_id": str(staff.id)},
        )

    db.session.commit()
    return created_assignments


def reset_staff_password(
    staff: StaffProfile,
    actor_user_id: uuid.UUID,
    new_password: str | None = None,
    require_change_on_login: bool = True,
) -> str:
    if new_password:
        valid, err = validate_password_strength(new_password)
        if not valid:
            raise ValueError(err or "Weak password.")
        temp_pw = new_password
    else:
        temp_pw = generate_secure_temp_password(10)

    user = staff.user
    now = utc_now()
    user.password_hash = hash_password(temp_pw)
    user.must_change_password = require_change_on_login
    user.password_changed_at = now
    user.failed_login_attempts = 0
    user.locked_until = None

    db.session.execute(
        sa.update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    record_audit_log(
        action="staff.password_reset",
        entity_type="staff_profile",
        entity_id=str(staff.id),
        actor_user_id=actor_user_id,
    )
    db.session.commit()
    return temp_pw


def get_staff_daily_stats(staff: StaffProfile, target_date: date) -> dict:
    """Compute scheduled vs completed delivery counts and litres for a staff member on a date."""
    assigned_customers = db.session.scalars(
        sa.select(Customer)
        .join(StaffAssignment, StaffAssignment.customer_id == Customer.id)
        .where(
            StaffAssignment.staff_id == staff.id,
            StaffAssignment.is_active.is_(True),
            Customer.is_deleted.is_(False),
            Customer.is_active.is_(True),
            Customer.service_start_date <= target_date,
            sa.or_(
                Customer.service_end_date.is_(None),
                Customer.service_end_date >= target_date,
            ),
        )
    ).all()

    customer_ids = [c.id for c in assigned_customers]
    morning_expected = sum(1 for c in assigned_customers if c.morning_enabled)
    evening_expected = sum(1 for c in assigned_customers if c.evening_enabled)
    total_expected = morning_expected + evening_expected

    if not customer_ids:
        return {
            "staff_id": str(staff.id),
            "full_name": staff.full_name,
            "assigned_area": staff.assigned_area,
            "date": target_date.isoformat(),
            "assigned_customers": 0,
            "morning_expected": 0,
            "morning_completed": 0,
            "evening_expected": 0,
            "evening_completed": 0,
            "pending_entries": 0,
            "total_ml": 0,
            "total_litres": "0.000",
            "completion_percentage": 100.0,
        }

    records = db.session.scalars(
        sa.select(DailyConsumption).where(
            DailyConsumption.customer_id.in_(customer_ids),
            DailyConsumption.delivery_date == target_date,
        )
    ).all()

    morning_done_ids = {r.customer_id for r in records if r.session == "morning"}
    evening_done_ids = {r.customer_id for r in records if r.session == "evening"}

    morning_completed = sum(
        1 for c in assigned_customers if c.morning_enabled and c.id in morning_done_ids
    )
    evening_completed = sum(
        1 for c in assigned_customers if c.evening_enabled and c.id in evening_done_ids
    )
    completed_total = morning_completed + evening_completed
    pending_entries = max(0, total_expected - completed_total)
    total_ml = sum(r.quantity_ml for r in records)
    completion_pct = (
        round((completed_total / total_expected) * 100.0, 1)
        if total_expected > 0
        else 100.0
    )

    return {
        "staff_id": str(staff.id),
        "full_name": staff.full_name,
        "assigned_area": staff.assigned_area,
        "date": target_date.isoformat(),
        "assigned_customers": len(assigned_customers),
        "morning_expected": morning_expected,
        "morning_completed": morning_completed,
        "evening_expected": evening_expected,
        "evening_completed": evening_completed,
        "pending_entries": pending_entries,
        "total_ml": total_ml,
        "total_litres": f"{total_ml / 1000:.3f}",
        "completion_percentage": completion_pct,
    }
