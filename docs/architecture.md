# System Architecture

## Overview

Bill My Milk follows a decoupled three-tier web architecture with strict backend enforcement of all business rules, financial calculations, and data-isolation policies.

```mermaid
flowchart LR
    Browser["React + TypeScript SPA (Vercel)"] -->|"HTTPS JSON + Bearer JWT + HttpOnly Cookie"| API["Flask REST API + Gunicorn (Render)"]
    API -->|"SQLAlchemy 2.0 + psycopg3"| PG[("Managed PostgreSQL")]
    API -->|"Private S3 API (boto3)"| S3[("Private Object Storage (R2 / S3)")]
    API -->|"HTTPS Graph API (Media + Messages)"| Meta["Meta WhatsApp Business Cloud API"]
    Meta -->|"Signed Webhook Callbacks"| API
    Worker["Scheduled Job / CLI (retry-whatsapp)"] --> API
```

## Component Responsibilities

### 1. Frontend (`frontend/`)
- Built with **React 19 + TypeScript + Vite + Tailwind CSS**.
- Stores short-lived JWT access tokens **only in React memory** (never in `localStorage`).
- Stores only the anti-CSRF double-submit token (`billmymilk_csrf_refresh`) in storage to rehydrate the session via `POST /api/v1/auth/refresh` using the backend's `HttpOnly` refresh cookie.
- Provides four dedicated role portals and route guards:
  - `/manager/login` & `/manager` for Manager Admin provisioning only
  - `/admin/*` for dairy administrators
  - `/staff/*` mobile-first delivery UI for field staff
  - `/customer/*` self-service portal for subscribers

### 2. Backend API (`backend/`)
- Flask application factory (`app/__init__.py`) separating configuration (`config.py`), extensions (`extensions.py`), SQLAlchemy models (`app/models/`), Marshmallow validation (`app/schemas/`), domain services (`app/services/`), RBAC decorators (`app/permissions/`), and versioned `/api/v1` blueprints (`app/routes/`).
- Business timezone is standardized to `Asia/Kolkata` (`app/utils/timezone.py`), storing UTC timestamps in PostgreSQL and converting cleanly for daily delivery dates and billing period boundaries.
- Financial arithmetic uses `decimal.Decimal` (`app/utils/money.py`) exclusively; milk quantities are stored as integer millilitres (`quantity_ml`).

### 3. Persistence & Storage
- **PostgreSQL** stores all relational records, partial unique indexes, check constraints, and immutable audit logs.
- **Private Invoice Storage (`app/storage/invoice_storage.py`)** stores generated PDF invoices using `PostgresPrivateStorage` (default zero-cost production durable storage in PostgreSQL `stored_files`), optional `S3PrivateStorage`, or `LocalPrivateStorage` (local development only; never on Render because its container disk is ephemeral). Files are never exposed publicly; downloads go through authenticated endpoints (`GET /api/v1/invoices/<id>/download`).

### 4. External Integrations
- **Meta WhatsApp Business Cloud API (`app/services/whatsapp_service.py`)**:
  - Uploads invoice PDFs directly to Meta's `/media` endpoint so PDFs never require public S3 URLs.
  - Supports `"disabled"`, `"mock"` (dev/test only), and `"meta_cloud"` providers.
  - Verifies incoming webhook status updates (`sent`, `delivered`, `read`, `failed`) via HMAC-SHA256 `X-Hub-Signature-256`.
