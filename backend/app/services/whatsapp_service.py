from datetime import timedelta
import hashlib
import hmac
import uuid
import requests
import sqlalchemy as sa
from flask import current_app
from extensions import db
from app.models.billing import MonthlyBill
from app.models.dairy import Customer
from app.models.integration import BusinessSetting, WhatsAppLog
from app.services.audit_service import record_audit_log
from app.services.pdf_service import ensure_invoice_pdf_generated, get_invoice_pdf_bytes
from app.utils.money import format_inr
from app.utils.timezone import utc_now
from app.utils.validators import is_valid_phone, to_whatsapp_e164_digits

MONTH_NAMES = [
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def get_whatsapp_integration_status() -> dict:
    provider = current_app.config.get("WHATSAPP_PROVIDER", "disabled").lower()
    env_name = current_app.config.get("ENV_NAME", "development")
    token_present = bool(current_app.config.get("META_WHATSAPP_TOKEN"))
    phone_id_present = bool(current_app.config.get("META_WHATSAPP_PHONE_NUMBER_ID"))
    app_secret_present = bool(current_app.config.get("META_WHATSAPP_APP_SECRET"))
    verify_token_present = bool(current_app.config.get("META_WHATSAPP_VERIFY_TOKEN"))

    if provider == "mock" and env_name == "production":
        return {
            "provider": "disabled",
            "configured": False,
            "mode": "disabled",
            "reason": "Mock WhatsApp provider cannot be used in production.",
        }

    if provider == "meta_cloud":
        configured = token_present and phone_id_present
        return {
            "provider": "meta_cloud",
            "configured": configured,
            "mode": "live" if configured else "unconfigured",
            "webhook_secret_configured": app_secret_present,
            "webhook_verify_token_configured": verify_token_present,
            "reason": (
                None
                if configured
                else "META_WHATSAPP_TOKEN and META_WHATSAPP_PHONE_NUMBER_ID are required."
            ),
        }

    if provider == "mock":
        return {
            "provider": "mock",
            "configured": True,
            "mode": "development_mock",
            "reason": "Development mock provider enabled. Real WhatsApp messages are not sent.",
        }

    return {
        "provider": "disabled",
        "configured": False,
        "mode": "unconfigured",
        "reason": "WhatsApp integration is not configured. Please configure your official Meta Business Cloud API credentials.",
    }


def build_invoice_message_text(bill: MonthlyBill, custom_message: str | None = None) -> str:
    if custom_message and custom_message.strip():
        return custom_message.strip()

    cust_snap = bill.customer_snapshot or {}
    biz_snap = bill.business_snapshot or {}
    customer_name = cust_snap.get("full_name") or (
        bill.customer.full_name if bill.customer else "Customer"
    )
    dairy_name = biz_snap.get("dairy_name") or "Bill My Milk"
    period_label = f"{MONTH_NAMES[bill.billing_month]} {bill.billing_year}"
    upi_line = f"\nUPI ID: {biz_snap['upi_id']}" if biz_snap.get("upi_id") else ""

    return (
        f"Hello {customer_name},\n"
        f"Your monthly milk invoice ({bill.invoice_number}) for {period_label} from {dairy_name} is ready.\n"
        f"Total Milk: {bill.total_litres:.3f} L\n"
        f"Current Charges: {format_inr(bill.milk_charges)}\n"
        f"Previous Balance: {format_inr(bill.previous_balance)}\n"
        f"Amount Due: {format_inr(bill.balance_due)}\n"
        f"Due Date: {bill.due_date.isoformat()}{upi_line}\n"
        f"Thank you for choosing {dairy_name}."
    )


PERMANENT_META_ERROR_CODES = {
    "100",
    "190",
    "131026",
    "131031",
    "131047",
    "132000",
    "132001",
    "132012",
    "INVALID_PHONE_NUMBER",
    "CUSTOMER_OPTED_OUT",
}


def _resolve_template_config() -> tuple[str, str, bool]:
    setting = db.session.get(BusinessSetting, 1)
    template_name = (
        (setting.whatsapp_default_template if setting else None)
        or current_app.config.get("META_WHATSAPP_DEFAULT_TEMPLATE")
        or "bill_my_milk_monthly_invoice"
    ).strip()
    template_lang = (
        current_app.config.get("META_WHATSAPP_TEMPLATE_LANG") or "en_US"
    ).strip()
    use_template = bool(current_app.config.get("META_WHATSAPP_USE_TEMPLATE", True))
    return template_name, template_lang, use_template


def _send_via_meta_cloud(
    *,
    recipient_e164: str,
    customer_name: str,
    invoice_number: str,
    period_label: str,
    amount_due_text: str,
    message_text: str,
    pdf_bytes: bytes,
    pdf_filename: str,
) -> tuple[bool, str | None, str | None, str | None]:
    """
    Upload private PDF invoice directly to Meta Cloud Media API and send either:
    - An approved Meta WhatsApp Business template message (with PDF header + parameters)
      for business-initiated monthly billing notifications outside the 24h window, or
    - A direct document message when template mode is explicitly disabled.
    Returns (ok, provider_message_id, error_code, error_message).
    """
    token = current_app.config.get("META_WHATSAPP_TOKEN", "")
    phone_number_id = current_app.config.get("META_WHATSAPP_PHONE_NUMBER_ID", "")
    api_version = current_app.config.get("META_WHATSAPP_API_VERSION", "v21.0")
    base_url = f"https://graph.facebook.com/{api_version}/{phone_number_id}"
    headers = {"Authorization": f"Bearer {token}"}

    try:
        media_resp = requests.post(
            f"{base_url}/media",
            headers=headers,
            data={"messaging_product": "whatsapp", "type": "application/pdf"},
            files={"file": (pdf_filename, pdf_bytes, "application/pdf")},
            timeout=20,
        )
        media_json = media_resp.json() if media_resp.content else {}
        if not media_resp.ok or "id" not in media_json:
            err = media_json.get("error", {})
            return (
                False,
                None,
                str(err.get("code", media_resp.status_code)),
                err.get("message", "Failed to upload PDF media to Meta WhatsApp API."),
            )

        media_id = media_json["id"]
        template_name, template_lang, use_template = _resolve_template_config()

        if use_template and template_name:
            msg_payload = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": recipient_e164,
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": template_lang},
                    "components": [
                        {
                            "type": "header",
                            "parameters": [
                                {
                                    "type": "document",
                                    "document": {
                                        "id": media_id,
                                        "filename": pdf_filename,
                                    },
                                }
                            ],
                        },
                        {
                            "type": "body",
                            "parameters": [
                                {"type": "text", "text": customer_name or "Customer"},
                                {"type": "text", "text": invoice_number},
                                {"type": "text", "text": period_label},
                                {"type": "text", "text": amount_due_text},
                            ],
                        },
                    ],
                },
            }
        else:
            msg_payload = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": recipient_e164,
                "type": "document",
                "document": {
                    "id": media_id,
                    "filename": pdf_filename,
                    "caption": message_text[:1024],
                },
            }

        msg_resp = requests.post(
            f"{base_url}/messages",
            headers={**headers, "Content-Type": "application/json"},
            json=msg_payload,
            timeout=20,
        )
        msg_json = msg_resp.json() if msg_resp.content else {}
        if not msg_resp.ok:
            err = msg_json.get("error", {})
            err_code = str(err.get("code", msg_resp.status_code))
            err_msg = err.get("message", "Failed to send WhatsApp invoice message.")
            if err_code in {"132000", "132001", "132012"}:
                err_msg = (
                    f"Meta template '{template_name}' ({template_lang}) mismatch or not approved: {err_msg}"
                )
            elif err_code == "190":
                err_msg = "Meta WhatsApp access token expired or invalid. Refresh META_WHATSAPP_TOKEN."
            return False, None, err_code, err_msg

        messages = msg_json.get("messages") or []
        provider_msg_id = messages[0].get("id") if messages else None
        return True, provider_msg_id, None, None
    except requests.RequestException as exc:
        return False, None, "NETWORK_ERROR", str(exc)


def _execute_send_log(log: WhatsAppLog, bill: MonthlyBill) -> WhatsAppLog:
    status_info = get_whatsapp_integration_status()
    max_retries = current_app.config.get("WHATSAPP_MAX_RETRIES", 3)
    log.max_attempts = max_retries
    log.attempt_count += 1
    log.provider = status_info["provider"]

    if not status_info["configured"]:
        log.status = "not_configured"
        log.error_code = "NOT_CONFIGURED"
        log.error_message = status_info["reason"]
        log.next_retry_at = None
        return log

    if not is_valid_phone(log.recipient_phone):
        log.status = "failed"
        log.error_code = "INVALID_PHONE_NUMBER"
        log.error_message = (
            f"Phone number '{log.recipient_phone}' is invalid for WhatsApp Cloud API (expected 10-15 digits)."
        )
        log.next_retry_at = None
        return log

    recipient_e164 = to_whatsapp_e164_digits(log.recipient_phone)
    if len(recipient_e164) < 10 or len(recipient_e164) > 15:
        log.status = "failed"
        log.error_code = "INVALID_PHONE_NUMBER"
        log.error_message = (
            f"Normalized E.164 recipient '{recipient_e164}' must be 10-15 digits."
        )
        log.next_retry_at = None
        return log

    ensure_invoice_pdf_generated(bill)
    pdf_bytes, filename = get_invoice_pdf_bytes(bill)
    log.media_filename = filename

    if status_info["provider"] == "mock":
        log.status = "sent"
        log.provider_message_id = f"mock_wamid_{uuid.uuid4().hex[:20]}"
        log.sent_at = utc_now()
        log.error_code = None
        log.error_message = None
        log.next_retry_at = None
        return log

    cust_snap = bill.customer_snapshot or {}
    customer_name = cust_snap.get("full_name") or (
        bill.customer.full_name if bill.customer else "Customer"
    )
    period_label = f"{MONTH_NAMES[bill.billing_month]} {bill.billing_year}"
    amount_due_text = format_inr(bill.balance_due)

    ok, wamid, err_code, err_msg = _send_via_meta_cloud(
        recipient_e164=recipient_e164,
        customer_name=customer_name,
        invoice_number=bill.invoice_number,
        period_label=period_label,
        amount_due_text=amount_due_text,
        message_text=log.message_body,
        pdf_bytes=pdf_bytes,
        pdf_filename=filename,
    )
    if ok:
        log.status = "sent"
        log.provider_message_id = wamid
        log.sent_at = utc_now()
        log.error_code = None
        log.error_message = None
        log.next_retry_at = None
    else:
        log.status = "failed"
        log.error_code = err_code
        log.error_message = err_msg
        if err_code not in PERMANENT_META_ERROR_CODES and log.attempt_count < log.max_attempts:
            backoff_minutes = 5 * (2 ** (log.attempt_count - 1))
            log.next_retry_at = utc_now() + timedelta(minutes=backoff_minutes)
        else:
            log.next_retry_at = None
    return log


def send_invoice_via_whatsapp(
    bill: MonthlyBill,
    actor_user_id: uuid.UUID,
    *,
    custom_message: str | None = None,
    force_resend: bool = False,
) -> WhatsAppLog:
    customer = db.session.get(Customer, bill.customer_id)
    if customer is None:
        raise ValueError("Customer not found.")
    if customer.is_deleted:
        raise ValueError(
            f"Customer '{customer.full_name}' has been archived and cannot receive WhatsApp notifications."
        )
    if not customer.whatsapp_opt_in:
        raise ValueError(
            f"Customer '{customer.full_name}' has opted out of WhatsApp invoice delivery."
        )
    if bill.status == "draft":
        raise ValueError("Finalize the invoice before sharing via WhatsApp.")

    idempotency_key = f"invoice:{bill.id}:v{bill.version}"
    existing = db.session.scalar(
        sa.select(WhatsAppLog).where(WhatsAppLog.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if existing.status in ("sent", "delivered", "read") and not force_resend:
            raise FileExistsError(
                f"Invoice {bill.invoice_number} was already sent via WhatsApp "
                f"(status: {existing.status})."
            )
        if existing.status in ("failed", "not_configured", "queued") or force_resend:
            existing.message_body = build_invoice_message_text(bill, custom_message)
            _execute_send_log(existing, bill)
            record_audit_log(
                action="whatsapp.invoice_retried",
                entity_type="whatsapp_log",
                entity_id=str(existing.id),
                actor_user_id=actor_user_id,
                after_state={"status": existing.status, "attempt": existing.attempt_count},
            )
            db.session.commit()
            return existing

    status_info = get_whatsapp_integration_status()
    message_text = build_invoice_message_text(bill, custom_message)
    log = WhatsAppLog(
        customer_id=customer.id,
        bill_id=bill.id,
        recipient_phone=customer.whatsapp_number,
        message_type="invoice",
        message_body=message_text,
        provider=status_info["provider"],
        status="queued",
        idempotency_key=idempotency_key,
        created_by_user_id=actor_user_id,
    )
    db.session.add(log)
    db.session.flush()

    _execute_send_log(log, bill)
    record_audit_log(
        action="whatsapp.invoice_share_attempted",
        entity_type="whatsapp_log",
        entity_id=str(log.id),
        actor_user_id=actor_user_id,
        after_state={
            "bill_id": str(bill.id),
            "invoice_number": bill.invoice_number,
            "provider": log.provider,
            "status": log.status,
            "provider_message_id": log.provider_message_id,
        },
    )
    db.session.commit()
    return log


def retry_whatsapp_log(log: WhatsAppLog, actor_user_id: uuid.UUID | None = None) -> WhatsAppLog:
    if log.status not in ("failed", "queued", "not_configured"):
        raise ValueError(f"Cannot retry WhatsApp log in '{log.status}' state.")
    if log.bill_id is None:
        raise ValueError("Cannot retry log without an associated invoice.")
    bill = db.session.get(MonthlyBill, log.bill_id)
    if bill is None:
        raise ValueError("Associated invoice no longer exists.")

    _execute_send_log(log, bill)
    record_audit_log(
        action="whatsapp.retry",
        entity_type="whatsapp_log",
        entity_id=str(log.id),
        actor_user_id=actor_user_id,
        after_state={"status": log.status, "attempt_count": log.attempt_count},
    )
    db.session.commit()
    return log


def verify_meta_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    app_secret = current_app.config.get("META_WHATSAPP_APP_SECRET", "")
    if not app_secret or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False
    provided_sig = signature_header[len("sha256=") :]
    expected_sig = hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected_sig, provided_sig)


def process_meta_webhook_payload(payload: dict) -> int:
    """Update WhatsAppLog statuses from official Meta Cloud API webhook notifications."""
    updated_count = 0
    now = utc_now()
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for status_event in value.get("statuses", []):
                wamid = status_event.get("id")
                new_status = status_event.get("status")
                if not wamid or not new_status:
                    continue
                log = db.session.scalar(
                    sa.select(WhatsAppLog).where(
                        WhatsAppLog.provider_message_id == wamid
                    )
                )
                if log is None:
                    continue
                if new_status == "sent":
                    log.status = "sent"
                    log.sent_at = log.sent_at or now
                elif new_status == "delivered":
                    log.status = "delivered"
                    log.delivered_at = now
                elif new_status == "read":
                    log.status = "read"
                    log.delivered_at = log.delivered_at or now
                    log.read_at = now
                elif new_status == "failed":
                    log.status = "failed"
                    errors = status_event.get("errors") or []
                    if errors:
                        log.error_code = str(errors[0].get("code", ""))
                        log.error_message = errors[0].get("title") or errors[0].get(
                            "message"
                        )
                updated_count += 1
    if updated_count:
        db.session.commit()
    return updated_count


def serialize_whatsapp_log(log: WhatsAppLog) -> dict:
    return {
        "id": str(log.id),
        "customer_id": str(log.customer_id),
        "customer_name": log.customer.full_name if log.customer else None,
        "bill_id": str(log.bill_id) if log.bill_id else None,
        "invoice_number": log.bill.invoice_number if log.bill else None,
        "billing_year": log.bill.billing_year if log.bill else None,
        "billing_month": log.bill.billing_month if log.bill else None,
        "recipient_phone": log.recipient_phone,
        "message_type": log.message_type,
        "message_body": log.message_body,
        "media_filename": log.media_filename,
        "provider": log.provider,
        "provider_message_id": log.provider_message_id,
        "status": log.status,
        "error_code": log.error_code,
        "error_message": log.error_message,
        "attempt_count": log.attempt_count,
        "max_attempts": log.max_attempts,
        "next_retry_at": log.next_retry_at.isoformat() if log.next_retry_at else None,
        "sent_at": log.sent_at.isoformat() if log.sent_at else None,
        "delivered_at": log.delivered_at.isoformat() if log.delivered_at else None,
        "read_at": log.read_at.isoformat() if log.read_at else None,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }
