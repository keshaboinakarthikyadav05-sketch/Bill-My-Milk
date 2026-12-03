#!/usr/bin/env python3
"""
Pre-deployment validation script for Bill My Milk production environment variables.
Exits non-zero if any required production variable is missing or insecure.
"""
import os
import sys

REQUIRED = [
    "SECRET_KEY",
    "JWT_SECRET_KEY",
    "DATABASE_URL",
    "FRONTEND_URL",
    "CORS_ORIGINS",
]


def main() -> int:
    errors = []
    if os.environ.get("FLASK_ENV") != "production":
        errors.append("FLASK_ENV must be set to 'production'.")

    for key in REQUIRED:
        if not os.environ.get(key):
            errors.append(f"Missing required env var: {key}")

    db_url = os.environ.get("DATABASE_URL", "")
    if db_url.startswith("sqlite"):
        errors.append("SQLite DATABASE_URL is prohibited in production.")

    for secret_key in ("SECRET_KEY", "JWT_SECRET_KEY"):
        val = os.environ.get(secret_key, "")
        if len(val) < 32 or "replace-with" in val or "dev-only" in val:
            errors.append(f"{secret_key} must be a strong random secret (>= 32 chars).")

    storage_backend = (os.environ.get("STORAGE_BACKEND") or "postgres").strip().lower()
    if storage_backend == "local_private":
        errors.append(
            "STORAGE_BACKEND='local_private' is not durable on Render (ephemeral filesystem). Use 'postgres' or 's3'."
        )
    elif storage_backend not in {"postgres", "s3"}:
        errors.append("STORAGE_BACKEND must be 'postgres' (PostgreSQL storage) or 's3' in production.")
    elif storage_backend == "s3":
        for key in ("STORAGE_BUCKET", "STORAGE_ACCESS_KEY", "STORAGE_SECRET_KEY"):
            if not os.environ.get(key):
                errors.append(f"Missing required env var for S3 storage: {key}")

    if os.environ.get("WHATSAPP_PROVIDER", "").lower() == "mock":
        errors.append("WHATSAPP_PROVIDER='mock' is not allowed in production.")

    samesite = os.environ.get("JWT_COOKIE_SAMESITE", "None").strip().lower()
    if samesite not in {"none", "lax", "strict"}:
        errors.append("JWT_COOKIE_SAMESITE must be None, Lax, or Strict.")
    if samesite == "none" and os.environ.get("JWT_COOKIE_SECURE", "true").strip().lower() != "true":
        errors.append("JWT_COOKIE_SECURE must be 'true' when JWT_COOKIE_SAMESITE=None.")

    for url_var in ("FRONTEND_URL", "CORS_ORIGINS"):
        val = os.environ.get(url_var, "").lower()
        if "localhost" in val or "127.0.0.1" in val:
            errors.append(f"{url_var} must point to deployed HTTPS origins, not localhost.")

    if (
        os.environ.get("MANAGER_INITIAL_PASSWORD")
        or os.environ.get("ADMIN_INITIAL_PASSWORD")
        or os.environ.get("ADMIN_SETUP_TOKEN")
    ):
        print(
            "WARNING: Initial bootstrap env vars are still set. Remove MANAGER_INITIAL_PASSWORD, ADMIN_INITIAL_PASSWORD, and ADMIN_SETUP_TOKEN after one-time setup.",
            file=sys.stderr,
        )

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print("OK: Production environment checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
