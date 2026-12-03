import sqlalchemy as sa
from extensions import db
from app.models.integration import WhatsAppLog
from app.services.whatsapp_service import get_whatsapp_integration_status, retry_whatsapp_log
from app.utils.timezone import utc_now


def process_due_whatsapp_retries() -> dict:
    """
    Retry failed WhatsApp sends that have not exhausted max_attempts and whose
    next_retry_at has arrived. Designed for persistent worker or cron execution.
    """
    status = get_whatsapp_integration_status()
    if not status["configured"]:
        return {"skipped": True, "reason": "whatsapp_not_configured", "processed": 0}

    now = utc_now()
    due_logs = db.session.scalars(
        sa.select(WhatsAppLog)
        .where(
            WhatsAppLog.status == "failed",
            WhatsAppLog.attempt_count < WhatsAppLog.max_attempts,
            sa.or_(
                WhatsAppLog.next_retry_at.is_(None),
                WhatsAppLog.next_retry_at <= now,
            ),
        )
        .order_by(WhatsAppLog.created_at.asc())
        .limit(50)
    ).all()

    succeeded = 0
    failed = 0
    for log in due_logs:
        try:
            updated = retry_whatsapp_log(log)
            if updated.status == "sent":
                succeeded += 1
            else:
                failed += 1
        except Exception:
            failed += 1

    return {"skipped": False, "processed": len(due_logs), "sent": succeeded, "failed": failed}
