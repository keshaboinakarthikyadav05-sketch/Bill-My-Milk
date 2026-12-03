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
    "STORAGE_BACKEND",
    "STORAGE_BUCKET",
    "STORAGE_ACCESS_KEY",
    "STORAGE_SECRET_KEY",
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

    if os.environ.get("STORAGE_BACKEND", "").lower() != "s3":
        errors.append("STORAGE_BACKEND must be 's3' (durable private object storage) in production.")

    if os.environ.get("WHATSAPP_PROVIDER", "").lower() == "mock":
        errors.append("WHATSAPP_PROVIDER='mock' is not allowed in production.")

    if os.environ.get("MANAGER_INITIAL_PASSWORD") or os.environ.get("ADMIN_INITIAL_PASSWORD"):
        print(
            "WARNING: Initial bootstrap password env var is still set. Remove MANAGER_INITIAL_PASSWORD / ADMIN_INITIAL_PASSWORD after one-time bootstrap.",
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
