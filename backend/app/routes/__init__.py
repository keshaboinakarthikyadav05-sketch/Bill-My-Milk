from app.routes.admin import admin_bp, milk_types_bp
from app.routes.auth import auth_bp
from app.routes.billing import billing_bp
from app.routes.corrections import corrections_bp
from app.routes.customer_portal import customer_portal_bp
from app.routes.customers import customers_bp
from app.routes.deliveries import deliveries_bp
from app.routes.docs import docs_bp
from app.routes.health import health_bp
from app.routes.invoices import invoices_bp
from app.routes.manager import manager_bp
from app.routes.payments import payments_bp
from app.routes.prices import prices_bp
from app.routes.reports import reports_bp
from app.routes.settings import settings_bp
from app.routes.staff import assignments_bp, staff_bp, staff_portal_bp
from app.routes.whatsapp import whatsapp_bp


def register_blueprints(flask_app):
    for bp in (
        health_bp,
        auth_bp,
        manager_bp,
        admin_bp,
        milk_types_bp,
        customers_bp,
        prices_bp,
        staff_bp,
        assignments_bp,
        staff_portal_bp,
        deliveries_bp,
        corrections_bp,
        customer_portal_bp,
        billing_bp,
        invoices_bp,
        payments_bp,
        reports_bp,
        whatsapp_bp,
        settings_bp,
        docs_bp,
    ):
        flask_app.register_blueprint(bp)
