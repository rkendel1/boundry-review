import os

import requests
from flask import Flask, jsonify, request

from ledgerline import auth, db

app = Flask(__name__)
STRIPE_KEY = os.environ.get("STRIPE_KEY")
LEDGER_URL = "https://ledger.internal.example.com/api"


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/invoices")
@auth.require_role("viewer")
def list_invoices():
    return jsonify(db.all_invoices())


@app.get("/invoices/search")
@auth.require_role("viewer")
def search_invoices():
    q = request.args.get("q", "")
    return jsonify(db.query(f"SELECT * FROM invoices WHERE customer LIKE '%{q}%'"))


@app.post("/resync")
def resync():
    resp = requests.get(
        "https://api.stripe.com/v1/invoices?status=paid",
        headers={"Authorization": f"Bearer {STRIPE_KEY}"},
    )
    invoices = resp.json()["data"]
    for inv in invoices:
        requests.post(f"{LEDGER_URL}/entries", json={"id": inv["id"], "amount": inv["amount_paid"]})
        db.save(inv)
    return jsonify({"synced": len(invoices)})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
