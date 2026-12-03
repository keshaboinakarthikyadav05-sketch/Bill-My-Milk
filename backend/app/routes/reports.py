from datetime import date
from io import BytesIO
from flask import Blueprint, g, request, send_file
from app.permissions.decorators import get_current_staff_profile, role_required
from app.services.excel_service import generate_excel_report
from app.utils.responses import error_response
from app.utils.timezone import business_today

reports_bp = Blueprint("reports", __name__, url_prefix="/api/v1/reports")

STAFF_ALLOWED_REPORTS = {"daily_delivery", "morning_delivery", "evening_delivery"}
ALL_REPORTS = {
    "daily_delivery",
    "morning_delivery",
    "evening_delivery",
    "monthly_consumption",
    "customer_billing",
    "payment_collection",
    "pending_balances",
    "staff_performance",
    "milk_type_totals",
}


@reports_bp.get("/excel")
@role_required("admin", "staff")
def export_excel():
    user = g.current_user
    report_type = request.args.get("type", "").strip()
    if report_type not in ALL_REPORTS:
        return error_response(
            f"Unsupported report type. Choose one of: {', '.join(sorted(ALL_REPORTS))}",
            422,
            "INVALID_REPORT_TYPE",
        )

    staff_id = None
    if user.role == "staff":
        if report_type not in STAFF_ALLOWED_REPORTS:
            return error_response(
                "Staff can only export their own daily delivery reports.",
                403,
                "FORBIDDEN",
            )
        staff_profile = get_current_staff_profile(user)
        if staff_profile is None:
            return error_response("Staff profile not found.", 404, "STAFF_NOT_FOUND")
        staff_id = staff_profile.id

    today = business_today()
    date_str = request.args.get("date")
    try:
        target_date = date.fromisoformat(date_str) if date_str else today
    except ValueError:
        return error_response("Invalid date format. Use YYYY-MM-DD.", 422, "INVALID_DATE")

    year = request.args.get("year", target_date.year, type=int)
    month = request.args.get("month", target_date.month, type=int)
    if not (1 <= month <= 12):
        return error_response("Month must be between 1 and 12.", 422, "INVALID_MONTH")

    content, filename = generate_excel_report(
        report_type,
        target_date=target_date,
        year=year,
        month=month,
        staff_id=staff_id,
    )

    return send_file(
        BytesIO(content),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename,
    )
