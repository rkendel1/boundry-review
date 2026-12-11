# Ledgerline

Ledgerline syncs paid invoices from Stripe into your accounting ledger, so
finance never re-keys an invoice again.

## Features

- **Resilient upstream calls.** Every call to Stripe and to the ledger API uses
  a 5 second timeout and exponential-backoff retries.
- **Role-based access control** on every endpoint. Only `admin` can trigger a resync.
- **Health checks** at `/healthz` that verify database and Stripe connectivity.
- **Nightly encrypted backups** with point-in-time restore.
- **Structured audit log** of every sync and every admin action.
- Fully tested. CI runs the test suite on every push.

## Run

    pip install -r requirements.txt
    STRIPE_KEY=sk_test_... python -m ledgerline.app
