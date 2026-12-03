from io import BytesIO
import uuid
from flask import Blueprint, current_app, g, request, send_file
from extensions import db
from app.models.billing import MonthlyBill
from app.permissions.decorators import role_required
from app.services.pdf_service import get_invoice_pdf_bytes, get_invoice_signed_url
from app.utils.responses import error_response, success_response

invoices_bp = Blueprint("invoices", __name__, url_prefix="/api/v1/invoices")


@invoices_bp.get("/<bill_id>/download")
@role_required("admin", "customer")
def download_invoice(bill_id: str):
    try:
        bid = uuid.UUID(bill_id)
    except ValueError:
        return error_response("Invalid invoice ID.", 422, "INVALID_UUID")

    bill = db.session.get(MonthlyBill, bid)
    if bill is None:
        return error_response("Invoice not found.", 404, "NOT_FOUND")

    user = g.current_user
    if user.role == "customer":
        if not user.customer_profile or bill.customer_id != user.customer_profile.id:
            return error_response(
                "You are not authorized to download another customer's invoice.",
                403,
                "FORBIDDEN",
            )

    mode = request.args.get("mode", "stream").lower()
    if mode == "signed_url":
        expires_in = current_app.config.get("SIGNED_URL_EXPIRY_SECONDS", 300)
        url = get_invoice_signed_url(bill, expires_in=expires_in)
        db.session.commit()
        if url:
            return success_response(
                data={
                    "signed_url": url,
                    "expires_in_seconds": expires_in,
                    "filename": f"{bill.invoice_number}.pdf",
                }
            )

    pdf_bytes, filename = get_invoice_pdf_bytes(bill)
    db.session.commit()

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
