# Bill My Milk Operations Guide

## 1. Manager Bootstrap & Administrator Onboarding
1. Ensure migrations (`flask --app wsgi:app db upgrade`) and one-time Manager bootstrap (`flask --app wsgi:app bootstrap-manager --strict`) have been run with `MANAGER_INITIAL_*` environment variables.
2. Remove `MANAGER_INITIAL_PASSWORD` from production environment variables immediately after bootstrapping.
3. Log in at `/manager/login` as the Manager. Bill My Milk enforces an immediate password change on `/change-password` on first login.
4. Use **Create Admin Account** on `/manager` to provision Administrator accounts and share the credentials securely.
5. Administrators log in at `/login`, complete initial password rotation if required, and visit **Settings & Logs** (`/admin/settings`) to configure Business Name, Phone, Email, Address, UPI ID, Payee Name, Invoice Prefix, and Payment Instructions.

## 2. Staff Onboarding & Customer Assignment
1. Go to **Delivery Staff** (`/admin/staff`) → **Add Staff**.
2. Enter full name, username, phone, assigned area, joining date, and whether the staff member is permitted to record customer payments.
3. Share the one-time generated temporary password securely with the staff member (they must change it upon first login).
4. Click the **Assign Customers** icon on a staff row to assign or reassign customers to that delivery person's route.

## 3. Customer Onboarding & Rate Changes
1. Go to **Customers** (`/admin/customers`) → **Add Customer**.
2. Enter full name, 10-digit WhatsApp number (which serves as their login username), address, area, milk type, per-litre rate, service start date, morning/evening delivery flags, and WhatsApp opt-in status.
3. Bill My Milk automatically generates a temporary initial password (first 4 uppercase letters of name + first 2 digits of WhatsApp number, e.g., `RAHU98`, or a secure random password fallback) and displays it **once**.
4. To revise a customer's milk rate mid-month (e.g., from ₹60/L to ₹65/L effective Dec 15), open Customer Details → **Price Schedule** and add the new rate with the exact effective date. Past deliveries keep their original applicable price.

## 4. Daily Milk Delivery Workflow (Staff & Admin)
1. Delivery staff sign in on mobile at `/staff` and open **Quick Entry** (`/staff/entry`).
2. Select Date (`Asia/Kolkata`) and Session (`Morning` or `Evening`). Only scheduled pending customers assigned to that staff member appear.
3. Tap preset quantities (`500 ml` through `4 L`), enter `Custom` millilitres, or tap `Not Taken` (`0 ml`), then tap **Save Entry** or **Bulk Save**.
4. If an entry requires adjustment later, customers can submit a **Correction Request** from `/customer/consumption`, and Admin reviews/applies corrections with a mandatory audit reason in **Deliveries & Audit** (`/admin/deliveries`).

## 5. Monthly Billing Workflow
1. At month end, Admin opens **Billing & Invoices** (`/admin/billing`), selects the billing Month & Year, and runs **Preview** or **Bulk Generate** (as Draft first or Finalize immediately).
2. Review any drafts, verify carried `previous_balance` and mid-month price splits, and click **Finalize** to lock immutable snapshots and generate private PDF invoices.
3. If a finalized invoice requires a discount/surcharge, click **Add Adjustment**. If missed/corrected deliveries require regenerating daily line items, click **Revise** to create a versioned revision (`-R2`) while preserving the original finalized invoice intact.

## 6. Payment Recording & Allocation
1. Open **Payments** (`/admin/payments`) → **Record Payment**.
2. Select customer, enter amount, date, method (`Cash`, `UPI`, `Bank Transfer`, `Other`), and optional transaction/UTR reference.
3. Leave target invoice blank for automatic FIFO allocation (opening balance → oldest unpaid invoice first), or target a specific invoice.
4. Mistakes can be corrected cleanly via **Void Payment** with a mandatory audit reason (never silently deleted).

## 7. WhatsApp Invoice Workflow
1. Configure Meta WhatsApp Business Cloud API credentials (`WHATSAPP_PROVIDER=meta_cloud`, `META_WHATSAPP_TOKEN`, `META_WHATSAPP_PHONE_NUMBER_ID`, `META_WHATSAPP_VERIFY_TOKEN`, `META_WHATSAPP_APP_SECRET`) in backend environment variables and register `https://<backend>/api/v1/whatsapp/webhook` in the Meta Developer App.
2. Open **WhatsApp** (`/admin/whatsapp`), select finalized invoices, click **Preview & Send** to verify recipients and opt-in eligibility, and confirm dispatch.
3. Inspect delivery/read receipts (`sent`, `delivered`, `read`, `failed`) and retry any failed deliveries cleanly.
