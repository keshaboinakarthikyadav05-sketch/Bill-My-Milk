# Bill My Milk – Smart Milk Billing & Delivery Management

**Smart Milk Billing & Delivery Management**

Bill My Milk is a production-ready multi-role dairy subscription, daily milk delivery, monthly billing, PDF/Excel reporting, and WhatsApp Business Cloud API invoicing platform built with **React + TypeScript + Vite + Tailwind CSS** and **Python + Flask + SQLAlchemy + PostgreSQL**.

---

## Key Features

- **Four Role-Isolated Portals**:
  - **Manager (`/manager/login` & `/manager`)**: Strictly restricted administration governance portal used only to create, view, activate/deactivate, and reset Administrator accounts with Manager activity audit logs (no access to dairy operational or customer billing endpoints).
  - **Admin**: Live PostgreSQL operational dashboard, customer management, effective-dated milk price schedules, delivery staff management & customer assignments, delivery correction & audit history, Decimal monthly billing (draft/finalize/adjust/revise), payment allocation & voiding, 9 Excel exports, PDF invoices, and official Meta WhatsApp Business Cloud API dispatch.
  - **Staff**: Mobile-first quick delivery entry (`500 ml` – `4 L`, custom millilitres, and `Not Taken`), bulk transactional saves, assigned-customer-only isolation, and daily completion tracking.
  - **Customer**: Daily morning/evening consumption viewer, monthly summaries, payment & balance history, secure PDF invoice downloads, and delivery correction requests.
- **Security**: Argon2id password hashing, one-time initial Manager bootstrap via environment variables (`bootstrap-manager`), forced password change on first login, public admin self-registration disabled (`403`), login rate limiting + account lockout, HttpOnly refresh cookie rotation with CSRF verification and DB-backed session revocation, strict backend RBAC, and private invoice object storage.

---

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, React Router, Tailwind CSS, Axios, React Hook Form, Zod, Recharts, Lucide Icons, Vitest.
- **Backend**: Python 3.11+ (tested on 3.14), Flask 3.1 (Application Factory), SQLAlchemy 2.0, Flask-Migrate (Alembic), PostgreSQL (`psycopg` v3), Flask-JWT-Extended, Flask-Limiter, Argon2-cffi, Marshmallow, ReportLab, OpenPyXL, Boto3, Gunicorn, Pytest.
- **Infrastructure**: Vercel (Frontend), Render (Backend Web Service + Managed PostgreSQL), S3-compatible private object storage (Cloudflare R2 / AWS S3), Official Meta WhatsApp Business Cloud API.

---

## Project Structure

```text
Dairy_Farm/
  frontend/
    src/
      components/        # DataTable, Modal, ConfirmDialog, StatusBadge, EmptyState
      context/           # AuthContext, ToastContext
      layouts/           # Role-aware DashboardLayout (desktop + mobile staff nav)
      pages/
        auth/            # LoginPage, ManagerLoginPage, ChangePasswordPage
        manager/         # ManagerDashboardPage (Admin account provisioning only)
        admin/           # AdminDashboard, Customers, Staff, Deliveries, Billing, Payments, Reports, WhatsApp, Settings
        staff/           # StaffDashboard, StaffQuickEntry, StaffCustomers, StaffHistory
        customer/        # CustomerDashboard, CustomerConsumption, CustomerBills, CustomerPayments
      routes/            # ProtectedRoute
      services/          # Axios client + in-memory Bearer + refresh/CSRF handling
      types/             # TypeScript domain models
      utils/             # INR formatting, IST date utilities
      test/              # Vitest + React Testing Library tests
    vercel.json
    package.json
  backend/
    app/
      models/            # Normalized PostgreSQL tables, constraints, partial unique indexes
      schemas/           # Marshmallow request validators
      routes/            # Versioned /api/v1 REST blueprints + OpenAPI/Swagger
      services/          # Business logic (auth, billing, payments, PDF, Excel, WhatsApp, bootstrap)
      permissions/       # RBAC & tenant/assignment isolation decorators
      utils/             # Money (Decimal), passwords (Argon2id), timezone (Asia/Kolkata), validators
      jobs/              # Retry worker for failed WhatsApp deliveries
      storage/           # Private S3-compatible and dev local-private invoice storage
    migrations/          # Alembic database migrations
    tests/               # Pytest automated test suite
    config.py
    extensions.py
    wsgi.py
    requirements.txt
  docs/                  # Architecture, Schema + ER diagram, API, Security, Deployment & Operations guides
  scripts/               # PostgreSQL backup, restore, and production env verification scripts
  .env.example
  .gitignore
  render.yaml
```

---

## Local Installation & Setup

### Prerequisites
- Python 3.11+ (3.12 recommended for Render; verified on Python 3.14.6)
- Node.js 20+ (verified on Node 24.18)
- PostgreSQL 15+ (verified on PostgreSQL 18.7)

### 1. Configure Environment
Copy `.env.example` to `.env` and fill in your local PostgreSQL credentials and secrets:
```powershell
Copy-Item .env.example .env
```
Ensure `DATABASE_URL` points to an existing local PostgreSQL database, and set `MANAGER_INITIAL_USERNAME`, `MANAGER_INITIAL_EMAIL`, and `MANAGER_INITIAL_PASSWORD` in your environment before bootstrapping.

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
$env:FLASK_ENV="development"
.\.venv\Scripts\flask.exe --app wsgi:app db upgrade
.\.venv\Scripts\flask.exe --app wsgi:app bootstrap-manager --strict
```

Run backend development server:
```powershell
$env:FLASK_ENV="development"
.\.venv\Scripts\python.exe wsgi.py
```
API docs (Swagger UI): `http://localhost:5000/api/v1/docs`  
Health check: `http://localhost:5000/api/v1/health`

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173` (proxying `/api` to `http://127.0.0.1:5000`).

---

## Automated Testing

### Backend (Pytest against PostgreSQL)
```powershell
cd backend
$env:FLASK_ENV="testing"
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:<password>@localhost:5432/dairyflow_test"
.\.venv\Scripts\python.exe -m pytest tests -v
```

### Frontend (TypeScript, Build & Vitest)
```powershell
cd frontend
npm run build
npm test
```

---

## Documentation Index

- [Architecture](docs/architecture.md)
- [Database Schema & ER Diagram](docs/database-schema.md)
- [API Documentation](docs/api-documentation.md)
- [Security Architecture & Limitations](docs/security.md)
- [Frontend Deployment (Vercel)](docs/deployment-vercel.md)
- [Backend Deployment (Render)](docs/deployment-backend.md)
- [Backup and Restore](docs/backup-and-restore.md)
- [Operations Guide](docs/operations-guide.md)
