# Database Schema & ER Diagram

Bill My Milk uses normalized PostgreSQL tables managed via Flask-Migrate / Alembic (`backend/migrations/`).

## Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_sessions : "has sessions"
    users ||--o| staff_profiles : "staff account"
    users ||--o| customers : "customer account"
    milk_types ||--o{ customers : "milk category"
    customers ||--o{ staff_assignments : "assigned to"
    staff_profiles ||--o{ staff_assignments : "delivers for"
    customers ||--o{ milk_price_history : "effective-dated rates"
    customers ||--o{ daily_consumption : "receives deliveries"
    staff_profiles ||--o{ daily_consumption : "records"
    customers ||--o{ customer_correction_requests : "requests fix"
    daily_consumption ||--o{ customer_correction_requests : "targets"
    customers ||--o{ monthly_bills : "billed monthly"
    monthly_bills ||--o{ bill_items : "daily breakdown"
    monthly_bills ||--o{ bill_adjustments : "adjustments"
    monthly_bills ||--o| invoice_file_records : "stored PDF"
    customers ||--o{ payments : "makes payments"
    payments ||--o{ payment_allocations : "allocates"
    monthly_bills ||--o{ payment_allocations : "settled by"
    customers ||--o{ whatsapp_logs : "receives messages"
    monthly_bills ||--o{ whatsapp_logs : "shared invoice"
    users ||--o{ audit_logs : "performs action"
```

## Tables & Constraints

| Table | Key Columns & Constraints | Purpose |
| :--- | :--- | :--- |
| `users` | `id` (UUID PK), `username`, `email`, `mobile_number`, `created_by`, functional unique indexes on `lower(username)` & `lower(email)`, `role` (`manager`/`admin`/`staff`/`customer`), `password_hash` (Argon2id), `must_change_password`, `failed_login_attempts`, `locked_until` | Authentication, hierarchy tracking, lockout, forced password rotation |
| `manager_activity_logs` | `id`, `manager_id` (FK `users`), `target_admin_id` (FK `users`), `action`, `details` (JSONB), `ip_address`, `created_at` | Immutable Manager portal activity audit trail |
| `user_sessions` | `id`, `user_id` (FK), `refresh_jti` (unique), `access_jti`, `revoked_at`, `expires_at` | Refresh token rotation and immediate session revocation |
| `milk_types` | `id`, `code` (unique), `name`, `default_price_per_litre` (`NUMERIC(10,2) > 0`) | Configurable milk types (`cow`, `buffalo`, custom) |
| `staff_profiles` | `id`, `user_id` (unique FK), `phone` (unique), `assigned_area`, `can_record_payments` | Delivery personnel profile & explicit payment permission flag |
| `customers` | `id`, `user_id` (unique FK), `customer_code` (unique), `whatsapp_number` (unique), `milk_type_id`, `service_start_date`, `service_end_date >= service_start_date`, `morning_enabled`, `evening_enabled`, `opening_balance` | Subscriber profile, service window, delivery schedule |
| `staff_assignments` | `id`, `customer_id`, `staff_id`, partial unique index on `(customer_id) WHERE is_active = true` | At most one active staff per customer while retaining assignment history |
| `milk_price_history` | `id`, `customer_id`, `price_per_litre > 0`, `effective_from`, `effective_to`, unique `(customer_id, effective_from)`, partial unique `(customer_id) WHERE effective_to IS NULL` | Non-overlapping effective-dated rate schedule per customer |
| `daily_consumption` | `id`, `customer_id`, `delivery_date`, `session`, `quantity_ml >= 0`, `status`, `applicable_price_per_litre`, unique `(customer_id, delivery_date, session)`, check constraint matching `not_taken <-> 0` and `delivered <-> > 0` | Morning/evening delivery records and admin correction metadata |
| `customer_correction_requests` | `id`, `customer_id`, `consumption_id`, `requested_date`, `session`, `requested_status`, `requested_quantity_ml`, `status` (`pending`/`approved`/`rejected`) | Customer-submitted dispute requests reviewed by admin |
| `monthly_bills` | `id`, `invoice_number` (unique), `customer_id`, `billing_year`, `billing_month`, `version`, `is_current`, partial unique `(customer_id, billing_year, billing_month) WHERE is_current = true`, `NUMERIC` money columns, JSONB snapshots | Monthly invoices with immutable finalized snapshots and revision links |
| `bill_items` | `id`, `bill_id` (FK), `delivery_date`, `morning_ml`, `evening_ml`, `total_ml`, `applicable_price_per_litre`, `daily_charge`, unique `(bill_id, delivery_date)` | Daily invoice lines matching PDF breakdown |
| `bill_adjustments` | `id`, `bill_id` (FK), `amount`, `reason` | Post-finalization discounts/surcharges without altering `milk_charges` |
| `payments` | `id`, `payment_number` (unique), `customer_id`, `bill_id`, `amount > 0`, `payment_method`, `is_voided` | Recorded customer payments and void records |
| `payment_allocations` | `id`, `payment_id`, `bill_id` (nullable = opening balance), `allocated_amount > 0` | Explicit rupee allocation preventing double-counting |
| `invoice_file_records` | `id`, `bill_id` (unique FK), `storage_backend`, `object_key`, `sha256_checksum` | Tracks PDF metadata across PostgreSQL, S3, or dev local storage |
| `stored_files` | `id`, `object_key` (unique), `content_type`, `file_size_bytes > 0`, `sha256_checksum`, `content` (`BYTEA`) | Durable private PostgreSQL file storage when external S3/R2 is not used |
| `whatsapp_logs` | `id`, `customer_id`, `bill_id`, `provider`, `provider_message_id`, `status`, `idempotency_key` (unique) | Send attempts, webhook delivery/read receipts, retry state |
| `audit_logs` | `id`, `actor_user_id`, `action`, `entity_type`, `entity_id`, `reason`, `before_state`, `after_state` | Immutable audit trail for sensitive operations |
| `business_settings` | `id` (singleton), `dairy_name`, `upi_id`, `invoice_prefix`, `default_due_days` | Configurable dairy profile and invoice payment instructions |
