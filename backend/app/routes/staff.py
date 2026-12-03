from datetime import date
import uuid
import sqlalchemy as sa
from flask import Blueprint, g, request
from extensions import db
from app.models.dairy import Customer, StaffAssignment, StaffProfile
from app.models.delivery import DailyConsumption
from app.permissions.decorators import get_current_staff_profile, role_required
from app.schemas import validate_payload
from app.schemas.auth import AdminResetPasswordSchema
from app.schemas.staff import (
    StaffAssignCustomersSchema,
    StaffCreateSchema,
    StaffUpdateSchema,
)
from app.services.customer_service import serialize_customer
from app.services.delivery_service import serialize_delivery
from app.services.staff_service import (
    assign_customers_to_staff,
    create_staff,
    get_staff_daily_stats,
    reset_staff_password,
    update_staff,
)
from app.utils.responses import error_response, paginate_query, success_response
from app.utils.timezone import business_today

staff_bp = Blueprint("staff", __name__, url_prefix="/api/v1/staff")
assignments_bp = Blueprint("assignments", __name__, url_prefix="/api/v1/assignments")
staff_portal_bp = Blueprint("staff_portal", __name__, url_prefix="/api/v1/staff-portal")


@staff_bp.get("")
@role_required("admin")
def list_staff():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    status = request.args.get("status", "all").lower()
    search = (request.args.get("q") or "").strip()

    query = db.session.query(StaffProfile)
    if status == "active":
        query = query.filter(StaffProfile.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(StaffProfile.is_active.is_(False))

    if search:
        like = f"%{search}%"
        query = query.filter(
            sa.or_(
                StaffProfile.full_name.ilike(like),
                StaffProfile.phone.ilike(like),
                StaffProfile.assigned_area.ilike(like),
            )
        )

    query = query.order_by(StaffProfile.full_name.asc())
    items, meta = paginate_query(query, page=page, per_page=per_page)
    today = business_today()
    data = []
    for s in items:
        d = s.to_dict()
        d["today_stats"] = get_staff_daily_stats(s, today)
        data.append(d)
    return success_response(data=data, meta=meta)


@staff_bp.post("")
@role_required("admin")
def create_staff_route():
    data = validate_payload(StaffCreateSchema, request.get_json(silent=True))
    try:
        staff, temp_password = create_staff(data, g.current_user.id)
    except ValueError as exc:
        return error_response(str(exc), 422, "VALIDATION_ERROR")

    return success_response(
        data={
            "staff": staff.to_dict(),
            "temporary_password": temp_password,
            "must_change_password": True,
        },
        message="Staff member created successfully.",
        status_code=201,
    )


@staff_bp.get("/<staff_id>")
@role_required("admin")
def get_staff_route(staff_id: str):
    try:
        sid = uuid.UUID(staff_id)
    except ValueError:
        return error_response("Invalid staff ID.", 422, "INVALID_UUID")
    staff = db.session.get(StaffProfile, sid)
    if staff is None:
        return error_response("Staff member not found.", 404, "NOT_FOUND")

    assigned = db.session.scalars(
        sa.select(Customer)
        .join(StaffAssignment, StaffAssignment.customer_id == Customer.id)
        .where(
            StaffAssignment.staff_id == staff.id,
            StaffAssignment.is_active.is_(True),
            Customer.is_deleted.is_(False),
        )
        .order_by(Customer.full_name.asc())
    ).all()

    data = staff.to_dict()
    data["today_stats"] = get_staff_daily_stats(staff, business_today())
    data["assigned_customers"] = [serialize_customer(c, include_balance=False) for c in assigned]
    return success_response(data=data)


@staff_bp.patch("/<staff_id>")
@role_required("admin")
def update_staff_route(staff_id: str):
    try:
        sid = uuid.UUID(staff_id)
    except ValueError:
        return error_response("Invalid staff ID.", 422, "INVALID_UUID")
    staff = db.session.get(StaffProfile, sid)
    if staff is None:
        return error_response("Staff member not found.", 404, "NOT_FOUND")

    data = validate_payload(StaffUpdateSchema, request.get_json(silent=True))
    try:
        updated = update_staff(staff, data, g.current_user.id)
    except ValueError as exc:
        return error_response(str(exc), 422, "VALIDATION_ERROR")
    return success_response(data=updated.to_dict(), message="Staff updated successfully.")


@staff_bp.post("/<staff_id>/reset-password")
@role_required("admin")
def reset_staff_password_route(staff_id: str):
    try:
        sid = uuid.UUID(staff_id)
    except ValueError:
        return error_response("Invalid staff ID.", 422, "INVALID_UUID")
    staff = db.session.get(StaffProfile, sid)
    if staff is None:
        return error_response("Staff member not found.", 404, "NOT_FOUND")

    data = validate_payload(AdminResetPasswordSchema, request.get_json(silent=True) or {})
    try:
        temp_pw = reset_staff_password(
            staff,
            g.current_user.id,
            new_password=data.get("new_password"),
            require_change_on_login=data.get("require_change_on_login", True),
        )
    except ValueError as exc:
        return error_response(str(exc), 422, "VALIDATION_ERROR")

    return success_response(
        data={"temporary_password": temp_pw},
        message="Staff password reset successfully.",
    )


@staff_bp.get("/<staff_id>/reports")
@role_required("admin")
def staff_monthly_report(staff_id: str):
    try:
        sid = uuid.UUID(staff_id)
    except ValueError:
        return error_response("Invalid staff ID.", 422, "INVALID_UUID")
    staff = db.session.get(StaffProfile, sid)
    if staff is None:
        return error_response("Staff member not found.", 404, "NOT_FOUND")

    today = business_today()
    year = request.args.get("year", today.year, type=int)
    month = request.args.get("month", today.month, type=int)
    if not (1 <= month <= 12):
        return error_response("Month must be between 1 and 12.", 422, "INVALID_MONTH")

    import calendar
    _, last_day = calendar.monthrange(year, month)
    start_d = date(year, month, 1)
    end_d = date(year, month, last_day)

    records = db.session.scalars(
        sa.select(DailyConsumption)
        .where(
            DailyConsumption.staff_id == staff.id,
            DailyConsumption.delivery_date >= start_d,
            DailyConsumption.delivery_date <= end_d,
        )
        .order_by(DailyConsumption.delivery_date.desc(), DailyConsumption.session.asc())
    ).all()

    total_ml = sum(r.quantity_ml for r in records)
    corrected_count = sum(1 for r in records if r.is_corrected)
    not_taken_count = sum(1 for r in records if r.status == "not_taken")

    return success_response(
        data={
            "staff": staff.to_dict(),
            "year": year,
            "month": month,
            "total_entries": len(records),
            "not_taken_entries": not_taken_count,
            "corrected_entries": corrected_count,
            "total_ml": total_ml,
            "total_litres": f"{total_ml / 1000:.3f}",
            "deliveries": [serialize_delivery(r) for r in records[:200]],
        }
    )


@assignments_bp.get("")
@role_required("admin")
def list_assignments():
    active_only = request.args.get("active_only", "true").lower() == "true"
    stmt = sa.select(StaffAssignment).order_by(StaffAssignment.created_at.desc())
    if active_only:
        stmt = stmt.where(StaffAssignment.is_active.is_(True))
    rows = db.session.scalars(stmt).all()
    return success_response(
        data=[
            {
                "id": str(a.id),
                "customer_id": str(a.customer_id),
                "customer_name": a.customer.full_name if a.customer else None,
                "customer_area": a.customer.area if a.customer else None,
                "staff_id": str(a.staff_id),
                "staff_name": a.staff.full_name if a.staff else None,
                "effective_from": a.effective_from.isoformat(),
                "effective_to": a.effective_to.isoformat() if a.effective_to else None,
                "is_active": a.is_active,
                "notes": a.notes,
            }
            for a in rows
        ]
    )


@assignments_bp.post("")
@role_required("admin")
def assign_customers_route():
    data = validate_payload(StaffAssignCustomersSchema, request.get_json(silent=True))
    staff = db.session.get(StaffProfile, data["staff_id"])
    if staff is None:
        return error_response("Staff member not found.", 404, "NOT_FOUND")

    try:
        assignments = assign_customers_to_staff(
            staff=staff,
            customer_ids=data["customer_ids"],
            actor_user_id=g.current_user.id,
            effective_from=data.get("effective_from"),
            notes=data.get("notes"),
        )
    except ValueError as exc:
        db.session.rollback()
        return error_response(str(exc), 422, "VALIDATION_ERROR")

    return success_response(
        data={"assigned_count": len(assignments), "staff_id": str(staff.id)},
        message=f"Assigned {len(assignments)} customer(s) to {staff.full_name}.",
    )


@staff_portal_bp.get("/dashboard")
@role_required("staff")
def staff_dashboard():
    staff_profile = get_current_staff_profile(g.current_user)
    if staff_profile is None:
        return error_response("Staff profile not found.", 404, "STAFF_NOT_FOUND")

    date_str = request.args.get("date")
    try:
        target_date = date.fromisoformat(date_str) if date_str else business_today()
    except ValueError:
        return error_response("Invalid date format. Use YYYY-MM-DD.", 422, "INVALID_DATE")

    stats = get_staff_daily_stats(staff_profile, target_date)
    stats["can_record_payments"] = staff_profile.can_record_payments
    return success_response(data=stats)
