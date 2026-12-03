import hmac
import uuid
import sqlalchemy as sa
from flask import Blueprint, current_app, g, request
from extensions import db
from app.models.billing import MonthlyBill
from app.models.integration import WhatsAppLog
from app.permissions.decorators import role_required
from app.schemas import validate_payload
from app.schemas.billing import WhatsAppBulkShareSchema, WhatsAppShareSchema
from app.services.whatsapp_service import (
    build_invoice_message_text,
    get_whatsapp_integration_status,
    process_meta_webhook_payload,
    retry_whatsapp_log,
    send_invoice_via_whatsapp,
    serialize_whatsapp_log,
    verify_meta_webhook_signature,
)
from app.utils.responses import error_response, paginate_query, success_response

whatsapp_bp = Blueprint("whatsapp", __name__, url_prefix="/api/v1/whatsapp")


@whatsapp_bp.get("/status")
@role_required("admin")
def whatsapp_status():
    return success_response(data=get_whatsapp_integration_status())


@whatsapp_bp.get("/logs")
@role_required("admin")
def list_whatsapp_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    status = request.args.get("status")
    customer_id = request.args.get("customer_id")

    query = db.session.query(WhatsAppLog)
    if status:
        query = query.filter(WhatsAppLog.status == status)
    if customer_id:
        try:
            query = query.filter(WhatsAppLog.customer_id == uuid.UUID(customer_id))
        except ValueError:
            return error_response("Invalid customer_id.", 422, "INVALID_UUID")

    query = query.order_by(WhatsAppLog.created_at.desc())
    items, meta = paginate_query(query, page=page, per_page=per_page)
    return success_response(data=[serialize_whatsapp_log(l) for l in items], meta=meta)


@whatsapp_bp.post("/preview-bulk")
@role_required("admin")
def preview_bulk_whatsapp():
    data = validate_payload(WhatsAppBulkShareSchema, request.get_json(silent=True))
    bills = db.session.scalars(
        sa.select(MonthlyBill).where(MonthlyBill.id.in_(data["bill_ids"]))
    ).all()

    previews = []
    for bill in bills:
        customer = bill.customer
        idem_key = f"invoice:{bill.id}:v{bill.version}"
        existing_sent = db.session.scalar(
            sa.select(WhatsAppLog).where(
                WhatsAppLog.idempotency_key == idem_key,
                WhatsAppLog.status.in_(["sent", "delivered", "read"]),
            )
        )
        eligible = (
            customer is not None
            and not customer.is_deleted
            and customer.whatsapp_opt_in
            and bill.status != "draft"
            and existing_sent is None
        )
        skip_reason = None
        if customer and customer.is_deleted:
            skip_reason = "Customer is archived"
        elif bill.status == "draft":
            skip_reason = "Invoice is still a draft"
        elif customer and not customer.whatsapp_opt_in:
            skip_reason = "Customer opted out of WhatsApp"
        elif existing_sent is not None:
            skip_reason = f"Already sent ({existing_sent.status})"

        previews.append(
            {
                "bill_id": str(bill.id),
                "invoice_number": bill.invoice_number,
                "billing_year": bill.billing_year,
                "billing_month": bill.billing_month,
                "balance_due": f"{bill.balance_due:.2f}",
                "customer_name": customer.full_name if customer else "",
                "recipient_phone": customer.whatsapp_number if customer else "",
                "opt_in": customer.whatsapp_opt_in if customer else False,
                "already_sent": existing_sent is not None,
                "eligible": eligible,
                "skip_reason": skip_reason,
                "pdf_download_url": f"/invoices/{bill.id}/download",
                "message_preview": build_invoice_message_text(
                    bill, data.get("custom_message")
                ),
            }
        )

    return success_response(
        data={
            "integration_status": get_whatsapp_integration_status(),
            "previews": previews,
        }
    )


@whatsapp_bp.post("/send-invoice")
@role_required("admin")
def send_single_invoice():
    data = validate_payload(WhatsAppShareSchema, request.get_json(silent=True))
    bill = db.session.get(MonthlyBill, data["bill_id"])
    if bill is None:
        return error_response("Invoice not found.", 404, "NOT_FOUND")

    force = (
        request.args.get("force", "false").lower() == "true"
        or bool(data.get("force_resend", False))
    )
    try:
        log = send_invoice_via_whatsapp(
            bill,
            g.current_user.id,
            custom_message=data.get("custom_message"),
            force_resend=force,
        )
    except FileExistsError as exc:
        return error_response(str(exc), 409, "ALREADY_SENT")
    except ValueError as exc:
        return error_response(str(exc), 422, "WHATSAPP_VALIDATION_ERROR")

    status_code = 200 if log.status == "sent" else 202
    msg = (
        "Invoice dispatched via WhatsApp."
        if log.status == "sent"
        else f"WhatsApp share recorded with status '{log.status}': {log.error_message or ''}"
    )
    return success_response(
        data=serialize_whatsapp_log(log), message=msg, status_code=status_code
    )


@whatsapp_bp.post("/send-bulk")
@role_required("admin")
def send_bulk_invoices():
    data = validate_payload(WhatsAppBulkShareSchema, request.get_json(silent=True))
    bills = db.session.scalars(
        sa.select(MonthlyBill).where(MonthlyBill.id.in_(data["bill_ids"]))
    ).all()

    force = (
        request.args.get("force", "false").lower() == "true"
        or bool(data.get("force_resend", False))
    )
    results = []
    skipped = []
    for bill in bills:
        try:
            log = send_invoice_via_whatsapp(
                bill,
                g.current_user.id,
                custom_message=data.get("custom_message"),
                force_resend=force,
            )
            results.append(serialize_whatsapp_log(log))
        except (ValueError, FileExistsError) as exc:
            skipped.append(
                {
                    "bill_id": str(bill.id),
                    "invoice_number": bill.invoice_number,
                    "reason": str(exc),
                }
            )

    return success_response(
        data={
            "processed_count": len(results),
            "skipped_count": len(skipped),
            "logs": results,
            "skipped": skipped,
        },
        message=f"Processed {len(results)} WhatsApp send attempt(s); skipped {len(skipped)}.",
    )


@whatsapp_bp.post("/logs/<log_id>/retry")
@role_required("admin")
def retry_whatsapp_route(log_id: str):
    try:
        lid = uuid.UUID(log_id)
    except ValueError:
        return error_response("Invalid log ID.", 422, "INVALID_UUID")

    log = db.session.get(WhatsAppLog, lid)
    if log is None:
        return error_response("WhatsApp log not found.", 404, "NOT_FOUND")

    try:
        updated = retry_whatsapp_log(log, actor_user_id=g.current_user.id)
    except ValueError as exc:
        return error_response(str(exc), 422, "RETRY_ERROR")

    return success_response(
        data=serialize_whatsapp_log(updated),
        message=f"Retry completed with status '{updated.status}'.",
    )


@whatsapp_bp.get("/webhook")
def verify_whatsapp_webhook():
    """Meta WhatsApp Cloud API webhook verification handshake."""
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token") or ""
    challenge = request.args.get("hub.challenge") or ""
    expected_token = current_app.config.get("META_WHATSAPP_VERIFY_TOKEN") or ""

    if (
        mode == "subscribe"
        and expected_token
        and hmac.compare_digest(token, expected_token)
    ):
        return challenge, 200, {"Content-Type": "text/plain"}
    return error_response("Webhook verification failed.", 403, "WEBHOOK_FORBIDDEN")


@whatsapp_bp.post("/webhook")
def receive_whatsapp_webhook():
    """Meta WhatsApp Cloud API delivery/read status callback with HMAC-SHA256 verification."""
    raw_body = request.get_data(cache=True)
    sig_header = request.headers.get("X-Hub-Signature-256")
    if not verify_meta_webhook_signature(raw_body, sig_header):
        return error_response(
            "Invalid or missing Meta webhook signature.", 401, "INVALID_WEBHOOK_SIGNATURE"
        )

    payload = request.get_json(silent=True) or {}
    updated = process_meta_webhook_payload(payload)
    return success_response(data={"updated_statuses": updated})
