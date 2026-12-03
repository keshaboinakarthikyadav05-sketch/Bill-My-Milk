from flask import Blueprint, current_app, jsonify

docs_bp = Blueprint("docs", __name__, url_prefix="/api/v1")


@docs_bp.get("/openapi.json")
def openapi_spec():
    """Generate live OpenAPI 3.0 specification from registered Flask routes."""
    paths: dict = {}
    for rule in current_app.url_map.iter_rules():
        if not rule.rule.startswith("/api/v1"):
            continue
        # Convert Flask <param> to OpenAPI {param}
        path = rule.rule
        params = []
        for arg in rule.arguments:
            path = path.replace(f"<{arg}>", f"{{{arg}}}")
            params.append(
                {
                    "name": arg,
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string"},
                }
            )

        methods = [
            m.lower() for m in rule.methods if m not in ("HEAD", "OPTIONS")
        ]
        tag = rule.endpoint.split(".")[0].replace("_", " ").title()
        path_item = paths.setdefault(path, {})
        for method in methods:
            op: dict = {
                "tags": [tag],
                "summary": rule.endpoint.replace(".", " - ").replace("_", " "),
                "responses": {
                    "200": {"description": "Successful response"},
                    "401": {"description": "Authentication required or invalid token"},
                    "403": {"description": "Forbidden or password change required"},
                    "422": {"description": "Validation error"},
                },
            }
            if params:
                op["parameters"] = params
            if not rule.rule.endswith(
                (
                    "/health",
                    "/login",
                    "/manager/login",
                    "/manager/recovery-request",
                    "/refresh",
                    "/webhook",
                    "/openapi.json",
                    "/docs",
                )
            ):
                op["security"] = [{"bearerAuth": []}]
            path_item[method] = op

    spec = {
        "openapi": "3.0.3",
        "info": {
            "title": "Bill My Milk – Smart Milk Billing & Delivery Management API",
            "version": "1.0.0",
            "description": "Bill My Milk REST API for Manager Provisioning, Daily Milk Tracking, Smart Billing, Payments, Reports, and WhatsApp Business Cloud API.",
        },
        "servers": [{"url": "/"}],
        "components": {
            "securitySchemes": {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                }
            }
        },
        "paths": dict(sorted(paths.items())),
    }
    return jsonify(spec)


@docs_bp.get("/docs")
def swagger_ui():
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Bill My Milk API Documentation</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    window.onload = function() {
      SwaggerUIBundle({
        url: '/api/v1/openapi.json',
        dom_id: '#swagger-ui',
        presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset],
      });
    };
  </script>
</body>
</html>"""
    return html, 200, {"Content-Type": "text/html; charset=utf-8"}
