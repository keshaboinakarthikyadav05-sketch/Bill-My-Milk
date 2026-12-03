import uuid
import sqlalchemy as sa
from flask import Blueprint, g, request
from extensions import db
from app.models.delivery import CustomerCorrectionRequest
from app.permissions.decorators import role_required
from app.schemas import validate_payload
from app.schemas.delivery import (
    CorrectionReviewSchema,
    CustomerCorrectionRequestSchema,
)
from app.services.delivery_service import (
    review_customer_correction_request,
    submit_customer_correction_request,
)
from app.utils.responses import error_response, paginate_query, success_response

corrections_bp = Blueprint(
    "corrections", __name__, url_prefix="/api/v1/correction-requests"
)


def _serialize_request(req: CustomerCorrectionRequest) -> dict:
    return {
        "id": str(req.id),
        "customer_id": str(req.customer_id),
        "customer_name": req.customer.full_name if req.customer else None,
        "customer_code": req.customer.customer_code if req.customer else None,
        "consumption_id": str(req.consumption_id) if req.consumption_id else None,
        "requested_date": req.requested_date.isoformat(),
        "session": req.session,
        "requested_status": req.requested_status,
        "requested_quantity_ml": req.requested_quantity_ml,
        "reason": req.reason,
        "status": req.status,
        "review_notes": req.review_notes,
        "reviewed_at": req.reviewed_at.isoformat() if req.reviewed_at else None,
        "created_at": req.created_at.isoformat() if req.created_at else None,
    }


@corrections_bp.get("")
@role_required("admin", "customer")
def list_correction_requests():
    user = g.current_user
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    status = request.args.get("status")

    query = db.session.query(CustomerCorrectionRequest)
    if user.role == "customer":
        if not user.customer_profile:
            return error_response("Customer profile not found.", 404, "CUSTOMER_NOT_FOUND")
        query = query.filter(
            CustomerCorrectionRequest.customer_id == user.customer_profile.id
        )

    if status in ("pending", "approved", "rejected"):
        query = query.filter(CustomerCorrectionRequest.status == status)

    query = query.order_by(CustomerCorrectionRequest.created_at.desc())
    items, meta = paginate_query(query, page=page, per_page=per_page)
    return success_response(data=[_serialize_request(r) for r in items], meta=meta)


@corrections_bp.post("")
@role_required("customer")
def create_correction_request():
    customer = g.current_user.customer_profile
    if customer is None:
        return error_response("Customer profile not found.", 404, "CUSTOMER_NOT_FOUND")

    data = validate_payload(CustomerCorrectionRequestSchema, request.get_json(silent=True))
    try:
        req = submit_customer_correction_request(customer, data, g.current_user.id)
    except ValueError as exc:
        return error_response(str(exc), 422, "VALIDATION_ERROR")

    return success_response(
        data=_serialize_request(req),
        message="Correction request submitted for administrator review.",
        status_code=201,
    )


@corrections_bp.post("/<request_id>/review")
@role_required("admin")
def review_correction_request_route(request_id: str):
    try:
        rid = uuid.UUID(request_id)
    except ValueError:
        return error_response("Invalid request ID.", 422, "INVALID_UUID")

    req = db.session.get(CustomerCorrectionRequest, rid)
    if req is None:
        return error_response("Correction request not found.", 404, "NOT_FOUND")

    data = validate_payload(CorrectionReviewSchema, request.get_json(silent=True))
    try:
        reviewed = review_customer_correction_request(
            req,
            decision=data["decision"],
            review_notes=data["review_notes"],
            actor_user_id=g.current_user.id,
        )
    except ValueError as exc:
        return error_response(str(exc), 422, "VALIDATION_ERROR")

    return success_response(
        data=_serialize_request(reviewed),
        message=f"Correction request {reviewed.status}.",
    )
