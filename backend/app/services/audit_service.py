from flask import g, has_request_context, request
from flask_jwt_extended import get_jwt_identity
from extensions import db
from app.models.integration import AuditLog


def record_audit_log(
    action: str,
    entity_type: str,
    entity_id: str,
    *,
    actor_user_id=None,
    actor_role: str | None = None,
    reason: str | None = None,
    before_state: dict | None = None,
    after_state: dict | None = None,
) -> AuditLog:
    """Append an immutable audit log entry within the current database transaction."""
    ip_address = None
    user_agent = None

    if has_request_context():
        forwarded_for = request.headers.get("X-Forwarded-For", "")
        raw_ip = forwarded_for.split(",")[0].strip() if forwarded_for else (request.remote_addr or "")
        ip_address = raw_ip[:64] or None
        user_agent = (request.headers.get("User-Agent") or "")[:255] or None

        if actor_user_id is None:
            current_user = getattr(g, "current_user", None)
            if current_user is not None:
                actor_user_id = current_user.id
                actor_role = actor_role or current_user.role
            else:
                try:
                    identity = get_jwt_identity()
                    if identity:
                        actor_user_id = identity
                except RuntimeError:
                    pass

    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        reason=reason,
        before_state=before_state,
        after_state=after_state,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.session.add(entry)
    return entry
