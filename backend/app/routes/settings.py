from flask import Blueprint, g, request
from extensions import db
from app.permissions.decorators import auth_required, role_required
from app.schemas import validate_payload
from app.schemas.billing import BusinessSettingUpdateSchema
from app.services.audit_service import record_audit_log
from app.services.bootstrap_service import ensure_default_settings
from app.utils.responses import success_response

settings_bp = Blueprint("settings", __name__, url_prefix="/api/v1/settings")


def _serialize_settings(setting) -> dict:
    return {
        "dairy_name": setting.dairy_name,
        "tagline": setting.tagline,
        "phone": setting.phone,
        "email": setting.email,
        "address": setting.address,
        "gst_number": setting.gst_number,
        "upi_id": setting.upi_id,
        "upi_payee_name": setting.upi_payee_name,
        "bank_details": setting.bank_details,
        "payment_instructions": setting.payment_instructions,
        "invoice_prefix": setting.invoice_prefix,
        "default_due_days": setting.default_due_days,
        "timezone": setting.timezone,
        "whatsapp_default_template": setting.whatsapp_default_template,
        "updated_at": setting.updated_at.isoformat() if setting.updated_at else None,
    }


@settings_bp.get("")
@role_required("admin", "staff", "customer")
def get_settings():
    setting = ensure_default_settings()
    db.session.commit()
    return success_response(data=_serialize_settings(setting))


@settings_bp.put("")
@role_required("admin")
def update_settings():
    setting = ensure_default_settings()
    before = _serialize_settings(setting)
    data = validate_payload(BusinessSettingUpdateSchema, request.get_json(silent=True))

    for field in (
        "dairy_name",
        "tagline",
        "phone",
        "email",
        "address",
        "gst_number",
        "upi_id",
        "upi_payee_name",
        "bank_details",
        "payment_instructions",
        "invoice_prefix",
        "default_due_days",
        "whatsapp_default_template",
    ):
        if field in data:
            val = data[field]
            if isinstance(val, str):
                val = val.strip()
            setattr(setting, field, val)

    setting.updated_by_user_id = g.current_user.id
    after = _serialize_settings(setting)

    record_audit_log(
        action="settings.updated",
        entity_type="business_setting",
        entity_id="1",
        actor_user_id=g.current_user.id,
        before_state=before,
        after_state=after,
    )
    db.session.commit()
    return success_response(data=after, message="Business settings updated.")
