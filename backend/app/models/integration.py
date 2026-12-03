import uuid
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import relationship
from extensions import db
from app.utils.timezone import utc_now

WHATSAPP_STATUSES = (
    "queued",
    "sent",
    "delivered",
    "read",
    "failed",
    "not_configured",
)

JSON_VARIANT = sa.JSON().with_variant(
    postgresql.JSONB(astext_type=sa.Text()), "postgresql"
)


class WhatsAppLog(db.Model):
    __tablename__ = "whatsapp_logs"

    id = db.Column(sa.Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = db.Column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    bill_id = db.Column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("monthly_bills.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    recipient_phone = db.Column(sa.String(24), nullable=False)
    message_type = db.Column(sa.String(32), nullable=False, default="invoice")
    message_body = db.Column(sa.Text, nullable=False)
    media_filename = db.Column(sa.String(255), nullable=True)
    provider = db.Column(sa.String(32), nullable=False)
    provider_message_id = db.Column(sa.String(120), nullable=True, index=True)
    status = db.Column(
        sa.Enum(*WHATSAPP_STATUSES, name="whatsapp_status"),
        nullable=False,
        default="queued",
        index=True,
    )
    error_code = db.Column(sa.String(64), nullable=True)
    error_message = db.Column(sa.Text, nullable=True)
    attempt_count = db.Column(sa.Integer, nullable=False, default=0)
    max_attempts = db.Column(sa.Integer, nullable=False, default=3)
    next_retry_at = db.Column(sa.DateTime(timezone=True), nullable=True)
    idempotency_key = db.Column(sa.String(120), nullable=True, unique=True)
    sent_at = db.Column(sa.DateTime(timezone=True), nullable=True)
    delivered_at = db.Column(sa.DateTime(timezone=True), nullable=True)
    read_at = db.Column(sa.DateTime(timezone=True), nullable=True)
    created_by_user_id = db.Column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True
    )
    created_at = db.Column(sa.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    customer = relationship("Customer")
    bill = relationship("MonthlyBill")


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(sa.Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id = db.Column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_role = db.Column(sa.String(32), nullable=True)
    action = db.Column(sa.String(80), nullable=False, index=True)
    entity_type = db.Column(sa.String(64), nullable=False, index=True)
    entity_id = db.Column(sa.String(64), nullable=False, index=True)
    reason = db.Column(sa.Text, nullable=True)
    before_state = db.Column(JSON_VARIANT, nullable=True)
    after_state = db.Column(JSON_VARIANT, nullable=True)
    ip_address = db.Column(sa.String(64), nullable=True)
    user_agent = db.Column(sa.String(255), nullable=True)
    created_at = db.Column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )


class BusinessSetting(db.Model):
    __tablename__ = "business_settings"

    id = db.Column(sa.Integer, primary_key=True, default=1)
    dairy_name = db.Column(
        sa.String(160), nullable=False, default="Bill My Milk"
    )
    tagline = db.Column(
        sa.String(200),
        nullable=False,
        default="Smart Milk Billing & Delivery Management",
    )
    phone = db.Column(sa.String(32), nullable=False, default="")
    email = db.Column(sa.String(120), nullable=False, default="")
    address = db.Column(sa.Text, nullable=False, default="")
    gst_number = db.Column(sa.String(40), nullable=True)
    upi_id = db.Column(sa.String(120), nullable=True)
    upi_payee_name = db.Column(sa.String(120), nullable=True)
    bank_details = db.Column(sa.Text, nullable=True)
    payment_instructions = db.Column(
        sa.Text,
        nullable=False,
        default="Please pay by due date via UPI, bank transfer, or cash to your delivery staff.",
    )
    invoice_prefix = db.Column(sa.String(20), nullable=False, default="DF")
    default_due_days = db.Column(sa.Integer, nullable=False, default=7)
    timezone = db.Column(sa.String(64), nullable=False, default="Asia/Kolkata")
    whatsapp_default_template = db.Column(
        sa.String(120), nullable=False, default="bill_my_milk_monthly_invoice"
    )
    updated_by_user_id = db.Column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True
    )
    updated_at = db.Column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
