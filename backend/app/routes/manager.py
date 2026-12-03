import uuid
import sqlalchemy as sa
from flask import Blueprint, g, request
from extensions import db
from app.models.user import ManagerActivityLog, User
from app.permissions.decorators import role_required
from app.schemas import validate_payload
from app.schemas.manager import (
    ManagerCreateAdminSchema,
    ManagerResetAdminPasswordSchema,
)
from app.services.manager_service import (
    create_admin_by_manager,
    get_manager_dashboard_summary,
    list_admin_accounts,
    reset_admin_password_by_manager,
    serialize_manager_activity,
    set_admin_active_status,
)
from app.utils.responses import error_response, paginate_query, success_response

manager_bp = Blueprint("manager", __name__, url_prefix="/api/v1/manager")


def _parse_uuid(raw: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(raw)
    except ValueError:
        return None


@manager_bp.get("/dashboard")
@role_required("manager")
def manager_dashboard():
    return success_response(data=get_manager_dashboard_summary())


@manager_bp.get("/admins")
@role_required("manager")
def manager_list_admins():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search = (request.args.get("q") or "").strip()
    status = request.args.get("status", "all").lower()
    items, meta = list_admin_accounts(
        search=search, status=status, page=page, per_page=per_page
    )
    return success_response(data=items, meta=meta)


@manager_bp.post("/admins")
@role_required("manager")
def manager_create_admin():
    data = validate_payload(ManagerCreateAdminSchema, request.get_json(silent=True))
    try:
        admin = create_admin_by_manager(data, g.current_user.id)
    except ValueError as exc:
        msg = str(exc)
        code = 409 if "already registered" in msg else 422
        return error_response(msg, code, "ADMIN_CREATION_ERROR")

    return success_response(
        data={"admin": admin.to_safe_dict()},
        message=f"Administrator account '{admin.username}' created successfully.",
        status_code=201,
    )


@manager_bp.get("/admins/<admin_id>")
@role_required("manager")
def manager_get_admin(admin_id: str):
    aid = _parse_uuid(admin_id)
    if aid is None:
        return error_response("Invalid administrator ID.", 422, "INVALID_UUID")

    admin = db.session.get(User, aid)
    if admin is None or admin.role != "admin":
        return error_response("Administrator account not found.", 404, "NOT_FOUND")

    history = db.session.scalars(
        sa.select(ManagerActivityLog)
        .where(ManagerActivityLog.target_admin_user_id == admin.id)
        .order_by(ManagerActivityLog.created_at.desc())
        .limit(25)
    ).all()

    return success_response(
        data={
            "admin": admin.to_safe_dict(),
            "activity_history": [serialize_manager_activity(h) for h in history],
        }
    )


@manager_bp.post("/admins/<admin_id>/activate")
@role_required("manager")
def manager_activate_admin(admin_id: str):
    aid = _parse_uuid(admin_id)
    if aid is None:
        return error_response("Invalid administrator ID.", 422, "INVALID_UUID")
    admin = db.session.get(User, aid)
    if admin is None or admin.role != "admin":
        return error_response("Administrator account not found.", 404, "NOT_FOUND")

    updated = set_admin_active_status(
        admin, is_active=True, manager_user_id=g.current_user.id
    )
    return success_response(
        data=updated.to_safe_dict(),
        message=f"Administrator '{updated.username}' activated.",
    )


@manager_bp.post("/admins/<admin_id>/deactivate")
@role_required("manager")
def manager_deactivate_admin(admin_id: str):
    aid = _parse_uuid(admin_id)
    if aid is None:
        return error_response("Invalid administrator ID.", 422, "INVALID_UUID")
    admin = db.session.get(User, aid)
    if admin is None or admin.role != "admin":
        return error_response("Administrator account not found.", 404, "NOT_FOUND")

    updated = set_admin_active_status(
        admin, is_active=False, manager_user_id=g.current_user.id
    )
    return success_response(
        data=updated.to_safe_dict(),
        message=f"Administrator '{updated.username}' deactivated and active sessions revoked.",
    )


@manager_bp.post("/admins/<admin_id>/reset-password")
@role_required("manager")
def manager_reset_admin_password(admin_id: str):
    aid = _parse_uuid(admin_id)
    if aid is None:
        return error_response("Invalid administrator ID.", 422, "INVALID_UUID")
    admin = db.session.get(User, aid)
    if admin is None or admin.role != "admin":
        return error_response("Administrator account not found.", 404, "NOT_FOUND")

    payload = validate_payload(
        ManagerResetAdminPasswordSchema, request.get_json(silent=True) or {}
    )
    try:
        updated, temp_pw = reset_admin_password_by_manager(
            admin,
            manager_user_id=g.current_user.id,
            new_password=payload.get("new_password"),
            require_change_on_login=payload.get("require_change_on_login", True),
        )
    except ValueError as exc:
        return error_response(str(exc), 422, "WEAK_PASSWORD")

    return success_response(
        data={
            "admin": updated.to_safe_dict(),
            "temporary_password": temp_pw,
            "must_change_password": updated.must_change_password,
        },
        message=f"Password reset for administrator '{updated.username}'.",
    )


@manager_bp.get("/activity-logs")
@role_required("manager")
def manager_activity_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    action = request.args.get("action")
    target_admin_id = request.args.get("target_admin_id")

    query = db.session.query(ManagerActivityLog)
    if action:
        query = query.filter(ManagerActivityLog.action.ilike(f"%{action}%"))
    if target_admin_id:
        tid = _parse_uuid(target_admin_id)
        if tid is None:
            return error_response("Invalid target_admin_id.", 422, "INVALID_UUID")
        query = query.filter(ManagerActivityLog.target_admin_user_id == tid)

    query = query.order_by(ManagerActivityLog.created_at.desc())
    items, meta = paginate_query(query, page=page, per_page=per_page)
    return success_response(
        data=[serialize_manager_activity(l) for l in items], meta=meta
    )
