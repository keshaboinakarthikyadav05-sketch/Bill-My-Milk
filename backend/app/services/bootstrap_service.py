from decimal import Decimal
import sqlalchemy as sa
from flask import current_app
from extensions import db
from app.models.dairy import MilkType
from app.models.integration import BusinessSetting
from app.models.user import ManagerActivityLog, User, UserSession
from app.services.audit_service import record_audit_log
from app.utils.passwords import hash_password, validate_password_strength
from app.utils.timezone import utc_now


def ensure_default_settings() -> BusinessSetting:
    """Create singleton BusinessSetting row if missing (idempotent)."""
    setting = db.session.get(BusinessSetting, 1)
    if setting is None:
        setting = BusinessSetting(
            id=1,
            dairy_name="Bill My Milk",
            tagline="Smart Milk Billing & Delivery Management",
            phone="",
            email="",
            address="",
            invoice_prefix="BMM",
            default_due_days=7,
            timezone=current_app.config.get("TIMEZONE", "Asia/Kolkata"),
            whatsapp_default_template=current_app.config.get(
                "META_WHATSAPP_DEFAULT_TEMPLATE", "bill_my_milk_monthly_invoice"
            ),
        )
        db.session.add(setting)
        db.session.flush()
    return setting


def ensure_default_milk_types() -> list[MilkType]:
    """Ensure base milk categories exist idempotently without creating sample customers."""
    existing = db.session.scalars(sa.select(MilkType)).all()
    if existing:
        return list(existing)

    defaults = [
        MilkType(
            code="cow",
            name="Cow Milk",
            default_price_per_litre=Decimal("60.00"),
            is_active=True,
        ),
        MilkType(
            code="buffalo",
            name="Buffalo Milk",
            default_price_per_litre=Decimal("72.00"),
            is_active=True,
        ),
    ]
    db.session.add_all(defaults)
    db.session.flush()
    return defaults


def bootstrap_initial_admin(*, strict: bool = False) -> dict:
    """
    Idempotently create the first administrator from environment variables
    only if no administrator account exists yet.
    Never logs or returns the plaintext password.
    """
    ensure_default_settings()
    ensure_default_milk_types()

    existing_admin = db.session.scalar(
        sa.select(User).where(User.role == "admin").limit(1)
    )
    if existing_admin is not None:
        db.session.commit()
        return {
            "created": False,
            "reason": "admin_already_exists",
            "username": existing_admin.username,
        }

    username = (current_app.config.get("ADMIN_INITIAL_USERNAME") or "").strip()
    display_name = (current_app.config.get("ADMIN_INITIAL_NAME") or "").strip()
    initial_password = current_app.config.get("ADMIN_INITIAL_PASSWORD") or ""

    if not username or not display_name or not initial_password:
        db.session.commit()
        msg = (
            "ADMIN_INITIAL_USERNAME, ADMIN_INITIAL_NAME, and ADMIN_INITIAL_PASSWORD "
            "must be set to bootstrap the initial administrator."
        )
        if strict:
            raise RuntimeError(msg)
        return {"created": False, "reason": "bootstrap_env_not_configured"}

    collision = db.session.scalar(
        sa.select(User).where(sa.func.lower(User.username) == username.lower())
    )
    if collision is not None:
        raise RuntimeError(
            f"Cannot bootstrap admin: username '{username}' is already taken by another account."
        )

    admin_user = User(
        username=username,
        display_name=display_name,
        role="admin",
        password_hash=hash_password(initial_password),
        must_change_password=True,
        is_active=True,
    )
    db.session.add(admin_user)
    db.session.flush()

    record_audit_log(
        action="admin.bootstrap_created",
        entity_type="user",
        entity_id=str(admin_user.id),
        actor_user_id=admin_user.id,
        actor_role="admin",
        reason="One-time initial administrator bootstrap",
        after_state={
            "username": admin_user.username,
            "display_name": admin_user.display_name,
            "role": "admin",
            "must_change_password": True,
        },
    )
    db.session.commit()
    return {
        "created": True,
        "username": admin_user.username,
        "must_change_password": True,
    }


def bootstrap_initial_manager(*, strict: bool = False) -> dict:
    """
    Idempotently create the initial Manager account from environment variables
    only if no manager account exists yet. Requires immediate password change on first login.
    Never logs or returns the plaintext password.
    """
    ensure_default_settings()
    ensure_default_milk_types()

    existing_manager = db.session.scalar(
        sa.select(User).where(User.role == "manager").limit(1)
    )
    if existing_manager is not None:
        db.session.commit()
        return {
            "created": False,
            "reason": "manager_already_exists",
            "username": existing_manager.username,
        }

    username = (current_app.config.get("MANAGER_INITIAL_USERNAME") or "").strip()
    display_name = (current_app.config.get("MANAGER_INITIAL_NAME") or "").strip()
    email = (current_app.config.get("MANAGER_INITIAL_EMAIL") or username or "").strip().lower() or None
    initial_password = current_app.config.get("MANAGER_INITIAL_PASSWORD") or ""

    if not username or not display_name or not initial_password:
        db.session.commit()
        msg = (
            "MANAGER_INITIAL_USERNAME, MANAGER_INITIAL_NAME, and MANAGER_INITIAL_PASSWORD "
            "must be set to bootstrap the initial manager."
        )
        if strict:
            raise RuntimeError(msg)
        return {"created": False, "reason": "bootstrap_env_not_configured"}

    collision = db.session.scalar(
        sa.select(User).where(
            sa.or_(
                sa.func.lower(User.username) == username.lower(),
                sa.and_(
                    User.email.isnot(None),
                    sa.func.lower(User.email) == (email or "").lower(),
                ),
            )
        )
    )
    if collision is not None:
        raise RuntimeError(
            f"Cannot bootstrap manager: username/email '{username}' is already taken by another account."
        )

    manager_user = User(
        username=username,
        display_name=display_name,
        email=email,
        role="manager",
        password_hash=hash_password(initial_password),
        must_change_password=True,
        is_active=True,
    )
    db.session.add(manager_user)
    db.session.flush()

    db.session.add(
        ManagerActivityLog(
            manager_user_id=manager_user.id,
            action="manager_bootstrapped",
            target_admin_user_id=None,
            details={
                "username": manager_user.username,
                "email": manager_user.email,
                "must_change_password": True,
            },
        )
    )
    record_audit_log(
        action="manager.bootstrap_created",
        entity_type="user",
        entity_id=str(manager_user.id),
        actor_user_id=manager_user.id,
        actor_role="manager",
        reason="One-time initial manager bootstrap",
        after_state={
            "username": manager_user.username,
            "email": manager_user.email,
            "role": "manager",
            "must_change_password": True,
        },
    )
    db.session.commit()
    return {
        "created": True,
        "username": manager_user.username,
        "email": manager_user.email,
        "must_change_password": True,
    }


def reset_manager_password_from_cli(username_or_email: str, new_password: str) -> dict:
    """Secure backend-CLI recovery workflow for resetting a Manager account password."""
    ident = username_or_email.strip().lower()
    manager = db.session.scalar(
        sa.select(User).where(
            User.role == "manager",
            sa.or_(
                sa.func.lower(User.username) == ident,
                sa.and_(User.email.isnot(None), sa.func.lower(User.email) == ident),
            ),
        )
    )
    if manager is None:
        raise RuntimeError(f"Manager account '{username_or_email}' not found.")

    valid_pw, err_msg = validate_password_strength(new_password)
    if not valid_pw:
        raise RuntimeError(err_msg or "New password does not meet strength requirements.")

    now = utc_now()
    manager.password_hash = hash_password(new_password)
    manager.must_change_password = True
    manager.password_changed_at = now
    manager.failed_login_attempts = 0
    manager.locked_until = None

    db.session.execute(
        sa.update(UserSession)
        .where(UserSession.user_id == manager.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.session.add(
        ManagerActivityLog(
            manager_user_id=manager.id,
            action="manager_password_recovered_cli",
            details={"username": manager.username},
        )
    )
    record_audit_log(
        action="manager.password_recovered_cli",
        entity_type="user",
        entity_id=str(manager.id),
        actor_user_id=manager.id,
        actor_role="manager",
        reason="Manager password reset executed via server CLI",
    )
    db.session.commit()
    return {"reset": True, "username": manager.username, "must_change_password": True}
