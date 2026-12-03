# Security Architecture & Verification

## 1. Authentication & Credential Hygiene

- **Password Hashing**: Argon2id (`argon2-cffi`, `Type.ID`, `memory_cost=65536`, `time_cost=2`) for all users. Plaintext passwords are never stored, returned in GET endpoints, or written to logs/audit trails.
- **One-Time Initial Manager Bootstrap & Governance**:
  - `flask --app wsgi:app bootstrap-manager --strict` reads `MANAGER_INITIAL_NAME`, `MANAGER_INITIAL_USERNAME`, `MANAGER_INITIAL_EMAIL`, and `MANAGER_INITIAL_PASSWORD` strictly from environment variables and creates the Manager account idempotently (no duplicates on re-run).
  - `must_change_password = True` blocks every protected API endpoint (`403 PASSWORD_CHANGE_REQUIRED`) until the Manager sets a new strong password via `POST /api/v1/auth/change-password`.
  - Public `/admin-setup` (`POST /api/v1/auth/admin-setup`) and Admin-to-Admin creation (`POST /api/v1/admin/admins`) are disabled (`403`); Administrator accounts can ONLY be created, activated, deactivated, and reset by an authenticated Manager inside `/manager`.
  - Remove `MANAGER_INITIAL_PASSWORD` from Render environment variables immediately after bootstrap. Recovery of a forgotten Manager password is restricted to authenticated CLI execution (`flask --app wsgi:app reset-manager-password --identifier <username_or_email>`).
- **Customer Temporary Passwords**:
  - Generated once at creation using the business rule (first 4 uppercase ASCII letters + first 2 digits of WhatsApp number, e.g. `RAHU98`), falling back to a cryptographically random 10-character password when the name lacks 4 ASCII letters or the number lacks 2 digits.
  - `must_change_password = True` is enforced on first login.
- **Token Lifecycle & CSRF**:
  - Access tokens (15 min default) are kept only in browser React memory (`Authorization: Bearer`).
  - Refresh tokens (7 days default) are issued in `HttpOnly`, `Secure` (in production, defaulting to `SameSite=None` for cross-origin Vercel → Render hosting) cookies (`Path=/api/v1/auth`) paired with `X-CSRF-TOKEN` verification (`JWT_COOKIE_CSRF_PROTECT = True`).
  - Frontend stores only the non-secret `billmymilk_csrf_refresh` token and session hint in storage to synchronize refreshes and reloads while keeping all refresh/access credentials strictly out of persistent storage.
  - Every session is tracked in `user_sessions` (`refresh_jti`, `previous_refresh_jti`, `rotated_at`, `access_jti`, `revoked_at`) and checked via `jwt.token_in_blocklist_loader`, handling strict replay revocation while allowing a bounded concurrency grace window for React StrictMode / simultaneous API refreshes. Explicit logout, password change, admin revocation, deactivation, or customer archival revokes sessions immediately.
- **Brute-Force Protection**:
  - IP-based rate limiting via `Flask-Limiter` (`15 per minute` on `/auth/login`).
  - Per-account lockout (`LOGIN_MAX_ATTEMPTS=5`, `LOGIN_LOCKOUT_MINUTES=15`, returning HTTP `423`).

## 2. Authorization & Data Isolation

- **Role Enforcement & Strict Manager Isolation**: Every endpoint verifies JWT + active status + password-change status + role via `@role_required(...)`. `manager` is restricted exclusively to `/api/v1/manager/*` (Admin provisioning, status toggles, password reset, and activity logs) and receives `403 FORBIDDEN` on every dairy business endpoint (`customers`, `staff`, `deliveries`, `billing`, `payments`, `reports`, `whatsapp`, `settings`, `milk-types`, `admin`). Separate portals enforce login isolation (`manager` only via `/auth/manager/login`, `admin`/`staff`/`customer` via `/auth/login`).
- **Staff Assignment Isolation**: Staff endpoints filter queries by `StaffAssignment(staff_id, is_active=True)` and return `403 FORBIDDEN` on any direct access or delivery attempt for unassigned customers. Staff cannot alter prices, finalize bills, delete deliveries, or download PDFs. Staff cannot record payments unless `staff_profiles.can_record_payments = true`.
- **Customer Self-Isolation**: Customer portal endpoints derive `customer_id` exclusively from `g.current_user.customer_profile` on the server; client-supplied IDs for other customers return `403 FORBIDDEN`.

## 3. Transport, Headers & Storage Security

- **Security Headers**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cache-Control: no-store`, and strict `Content-Security-Policy` headers applied on every API response.
- **CORS**: Restricted strictly to `CORS_ORIGINS` (`supports_credentials=True`).
- **Private Invoices**: Production enforces durable storage (`STORAGE_BACKEND=postgres` by default, or `s3`) and rejects ephemeral `local_private` disk storage. Invoice PDFs stored in PostgreSQL (`stored_files`) are size-bounded, SHA-256 verified, and served strictly through authenticated endpoints (`@role_required("admin", "customer")` + ownership verification).
- **Error Handling**: Global Flask error handlers return standardized JSON errors without exposing stack traces, SQL errors, or secrets. `DEBUG` is forced `False` in all environments.

## 4. Known Security Limitations & Production Actions Required

1. **Rate-Limiting Storage**: By default, `RATELIMIT_STORAGE_URI=memory://` is per-worker. If scaling Render above 1 Gunicorn worker or multiple instances, provision a managed Redis instance and set `RATELIMIT_STORAGE_URI=redis://...`.
2. **Cross-Origin Refresh Cookies**: When deploying Vercel (`*.vercel.app`) and Render (`*.onrender.com`) on different domains, browsers with strict third-party cookie blocking (e.g., Safari ITP) may block cross-site cookies (`SameSite=None; Secure`). For production reliability across all browsers, serve frontend and API under the same root domain (e.g., `app.yourdomain.com` and `api.yourdomain.com`) with `JWT_COOKIE_SAMESITE=Lax` or configure a custom domain on both platforms.
3. **External Secrets**: Production requires strong 64-character `SECRET_KEY` and `JWT_SECRET_KEY` and managed PostgreSQL TLS (`sslmode=require`). Optional S3 credentials (`STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`) and Meta WhatsApp Business Cloud API credentials (`META_WHATSAPP_TOKEN`, `META_WHATSAPP_APP_SECRET`, etc.) are only needed when enabling those optional integrations.
