import uuid
import sqlalchemy as sa
from flask import Blueprint, g, request
from extensions import db
from app.models.dairy import Customer, MilkPriceHistory
from app.permissions.decorators import role_required
from app.schemas import validate_payload
from app.schemas.customer import MilkPriceUpdateSchema
from app.services.price_service import set_customer_price
from app.utils.money import to_decimal
from app.utils.responses import error_response, success_response

prices_bp = Blueprint("prices", __name__, url_prefix="/api/v1/customers")


@prices_bp.get("/<customer_id>/prices")
@role_required("admin", "customer")
def get_price_history(customer_id: str):
    try:
        cid = uuid.UUID(customer_id)
    except ValueError:
        return error_response("Invalid customer ID.", 422, "INVALID_UUID")

    customer = db.session.get(Customer, cid)
    if customer is None:
        return error_response("Customer not found.", 404, "NOT_FOUND")

    if g.current_user.role == "customer":
        if not g.current_user.customer_profile or g.current_user.customer_profile.id != customer.id:
            return error_response("Access denied.", 403, "FORBIDDEN")

    history = db.session.scalars(
        sa.select(MilkPriceHistory)
        .where(MilkPriceHistory.customer_id == customer.id)
        .order_by(MilkPriceHistory.effective_from.desc())
    ).all()
    return success_response(data=[h.to_dict() for h in history])


@prices_bp.post("/<customer_id>/prices")
@role_required("admin")
def add_customer_price(customer_id: str):
    try:
        cid = uuid.UUID(customer_id)
    except ValueError:
        return error_response("Invalid customer ID.", 422, "INVALID_UUID")

    customer = db.session.get(Customer, cid)
    if customer is None:
        return error_response("Customer not found.", 404, "NOT_FOUND")

    data = validate_payload(MilkPriceUpdateSchema, request.get_json(silent=True))
    try:
        entry = set_customer_price(
            customer,
            new_price=to_decimal(data["price_per_litre"]),
            effective_from=data["effective_from"],
            actor_user_id=g.current_user.id,
            reason=data.get("reason"),
        )
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return error_response(str(exc), 422, "INVALID_PRICE_EFFECTIVE_DATE")

    return success_response(
        data=entry.to_dict(),
        message="Milk price schedule updated.",
        status_code=201,
    )
