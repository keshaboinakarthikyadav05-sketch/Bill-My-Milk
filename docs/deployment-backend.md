# Backend & PostgreSQL Deployment Guide (Render)

## 1. Managed PostgreSQL Setup
1. Create a **Managed PostgreSQL** database on Render (or use the included `render.yaml` Blueprint) with database name `billmymilk` (or migrated existing DB) and a dedicated user (do NOT use SQLite).
2. Verify connection security uses TLS (`?sslmode=require` on external connections; Render internal connections stay within private networking).
3. Copy the **Internal Database URL** for the Render Web Service (`DATABASE_URL`). Note: `backend/config.py` automatically normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://`.

## 2. Invoice PDF Storage (Free PostgreSQL Storage Default — No Paid S3/R2 Needed)
By default in production (`STORAGE_BACKEND=postgres`), generated invoice PDFs are stored durably and privately in the PostgreSQL `stored_files` table (`BYTEA` with SHA-256 checksum & size limit validation). No Cloudflare R2 or AWS S3 account is required.

- **Do NOT use `STORAGE_BACKEND=local_private` in production on Render**: Render's ordinary container filesystem is ephemeral and is wiped on deploys or restarts.
- Optional S3 upgrade later: if you later want external S3/R2 storage, set `STORAGE_BACKEND=s3`, `STORAGE_ENDPOINT`, `STORAGE_REGION`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`.

## 3. Render Web Service Configuration
Create a **Web Service** linked to your GitHub repository (or deploy via `render.yaml`):
- **Root Directory**: `backend`
- **Runtime**: Python 3 (`backend/runtime.txt` specifies `python-3.12.8`)
- **Build Command**: `pip install -r requirements.txt`
- **Pre-Deploy Command** (controlled single-execution migration step): `flask --app wsgi:app db upgrade`
- **Start Command**: `flask --app wsgi:app db upgrade && gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 120` (runs migrations safely even on Render Free instances)
- **Health Check Path**: `/api/v1/health`

## 4. Required Production Environment Variables
Set these in Render → **Environment** (never commit them):
- `FLASK_ENV=production`
- `SECRET_KEY` (64+ random chars)
- `JWT_SECRET_KEY` (different 64+ random chars)
- `DATABASE_URL` (PostgreSQL URL)
- `FRONTEND_URL` & `CORS_ORIGINS` (`https://bill-my-milk-frontend.vercel.app`)
- `JWT_COOKIE_SECURE=true`
- `JWT_COOKIE_SAMESITE=None` (or `Lax` if using same root domain subdomains)
- `STORAGE_BACKEND=postgres` *(free PostgreSQL storage; only add `STORAGE_BUCKET`/`STORAGE_ACCESS_KEY`/`STORAGE_SECRET_KEY` if switching to `s3`)*
- `TIMEZONE=Asia/Kolkata`
- `LOG_LEVEL=INFO`
- One-time Manager bootstrap vars (temporary): `MANAGER_INITIAL_NAME`, `MANAGER_INITIAL_USERNAME`, `MANAGER_INITIAL_EMAIL`, `MANAGER_INITIAL_PASSWORD=<initial_secret>` (never store secrets in Git; delete `MANAGER_INITIAL_PASSWORD` once bootstrapped)
- Optional WhatsApp vars (when Meta Cloud API is active): `WHATSAPP_PROVIDER=meta_cloud`, `META_WHATSAPP_TOKEN`, `META_WHATSAPP_PHONE_NUMBER_ID`, `META_WHATSAPP_BUSINESS_ACCOUNT_ID`, `META_WHATSAPP_VERIFY_TOKEN`, `META_WHATSAPP_APP_SECRET`, `META_WHATSAPP_DEFAULT_TEMPLATE=bill_my_milk_monthly_invoice`, `META_WHATSAPP_TEMPLATE_LANG=en_US`, `META_WHATSAPP_USE_TEMPLATE=true`

## 5. Initial Manager Bootstrap & Admin Provisioning (One-Time)
1. Deploy the service and confirm `flask --app wsgi:app db upgrade` succeeded.
2. Open the Render Shell once and run:
   ```bash
   python ../scripts/check_production_env.py
   flask --app wsgi:app bootstrap-manager --strict
   ```
3. Immediately **delete `MANAGER_INITIAL_PASSWORD`** from Render Environment Variables so the bootstrap secret is removed from production.
4. Log in on `/manager/login` with your Manager credentials, update the initial Manager password on `/change-password`, and create/manage Admin accounts from `/manager`.

## 6. Background Retry Worker (Optional Cron)
If using WhatsApp Cloud API, add a Render Cron Job (`*/15 * * * *`) in `backend/` running:
```bash
flask --app wsgi:app retry-whatsapp
```

## 7. Deployment & Rollback Verification
```bash
curl -sS https://<your-backend>.onrender.com/api/v1/health
```
Confirm HTTP `200`, `"database": "healthy"`, `"schema_ready": true`, `"environment": "production"`, and `"storage_backend": "postgres"` (or `"s3"`).

To roll back the latest schema migration after restoring a PostgreSQL backup (`pg_restore`), run inside `backend/`:
```bash
flask --app wsgi:app db downgrade -1
```
