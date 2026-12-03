from datetime import date, timedelta
from decimal import Decimal
import uuid
import sqlalchemy as sa
from extensions import db
from app.models.billing import MonthlyBill
from app.models.dairy import Customer, MilkPriceHistory
from app.services.audit_service import record_audit_log
from app.utils.money import quantize_money


def get_effective_price(customer_id: uuid.UUID, target_date: date) -> Decimal | None:
    """Return applicable price per litre for a customer on a given date."""
    record = db.session.scalar(
        sa.select(MilkPriceHistory)
        .where(
            MilkPriceHistory.customer_id == customer_id,
            MilkPriceHistory.effective_from <= target_date,
            sa.or_(
                MilkPriceHistory.effective_to.is_(None),
                MilkPriceHistory.effective_to >= target_date,
            ),
        )
        .order_by(MilkPriceHistory.effective_from.desc())
        .limit(1)
    )
    if record is None:
        return None
    return quantize_money(record.price_per_litre)


def get_current_price_record(customer_id: uuid.UUID) -> MilkPriceHistory | None:
    record = db.session.scalar(
        sa.select(MilkPriceHistory)
        .where(
            MilkPriceHistory.customer_id == customer_id,
            MilkPriceHistory.effective_to.is_(None),
        )
        .order_by(MilkPriceHistory.effective_from.desc())
        .limit(1)
    )
    if record is not None:
        return record
    return db.session.scalar(
        sa.select(MilkPriceHistory)
        .where(MilkPriceHistory.customer_id == customer_id)
        .order_by(MilkPriceHistory.effective_from.desc())
        .limit(1)
    )


def set_customer_price(
    customer: Customer,
    new_price: Decimal,
    effective_from: date,
    actor_user_id: uuid.UUID,
    reason: str | None = None,
) -> MilkPriceHistory:
    """
    Create a new effective-dated price record for a customer without altering past prices.
    Rejects overlapping or contradictory effective dates and finalized billing periods.
    """
    quantized_price = quantize_money(new_price)
    if quantized_price <= Decimal("0.00"):
        raise ValueError("Price per litre must be greater than zero.")

    if effective_from < customer.service_start_date:
        raise ValueError(
            f"Effective date cannot precede customer service start date ({customer.service_start_date.isoformat()})."
        )

    if customer.service_end_date and effective_from > customer.service_end_date:
        raise ValueError(
            f"Effective date cannot be after customer service end date ({customer.service_end_date.isoformat()})."
        )

    # Disallow creating a price effective inside an already finalized period
    finalized_bill = db.session.scalar(
        sa.select(MonthlyBill)
        .where(
            MonthlyBill.customer_id == customer.id,
            MonthlyBill.is_current.is_(True),
            MonthlyBill.status.in_(["finalized", "revised", "adjusted"]),
            sa.or_(
                MonthlyBill.billing_year > effective_from.year,
                sa.and_(
                    MonthlyBill.billing_year == effective_from.year,
                    MonthlyBill.billing_month >= effective_from.month,
                ),
            ),
        )
        .limit(1)
    )
    if finalized_bill is not None:
        raise ValueError(
            f"Cannot set price effective {effective_from.isoformat()} because invoice "
            f"{finalized_bill.invoice_number} for {finalized_bill.billing_year}-{finalized_bill.billing_month:02d} "
            f"is already finalized."
        )

    latest = db.session.scalar(
        sa.select(MilkPriceHistory)
        .where(MilkPriceHistory.customer_id == customer.id)
        .order_by(MilkPriceHistory.effective_from.desc())
        .limit(1)
    )

    before_state = None
    if latest is not None:
        if effective_from <= latest.effective_from:
            raise ValueError(
                f"Effective date must be strictly after the latest price start date "
                f"({latest.effective_from.isoformat()}) to prevent overlapping periods."
            )
        before_state = latest.to_dict()
        if latest.effective_to is None or latest.effective_to >= effective_from:
            latest.effective_to = effective_from - timedelta(days=1)

    new_entry = MilkPriceHistory(
        customer_id=customer.id,
        price_per_litre=quantized_price,
        effective_from=effective_from,
        effective_to=None,
        created_by_user_id=actor_user_id,
        reason=reason or "Price updated by administrator",
    )
    db.session.add(new_entry)
    db.session.flush()

    record_audit_log(
        action="price.updated",
        entity_type="milk_price_history",
        entity_id=str(new_entry.id),
        actor_user_id=actor_user_id,
        reason=new_entry.reason,
        before_state=before_state,
        after_state=new_entry.to_dict(),
    )
    return new_entry
