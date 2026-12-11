import os

import requests

PAYMENTS = "https://payments.example.com/v2"
TOKEN = os.environ.get("PAYMENTS_TOKEN")


def send_reply(ticket_id, text):
    requests.post(f"https://helpdesk.example.com/tickets/{ticket_id}/reply", json={"text": text}, timeout=10)
    return "sent"


def close_ticket(ticket_id):
    requests.post(f"https://helpdesk.example.com/tickets/{ticket_id}/close", timeout=10)
    return "closed"


def issue_refund(order_id, amount_cents):
    r = requests.post(f"{PAYMENTS}/refunds", json={"order": order_id, "amount": amount_cents},
                      headers={"Authorization": f"Bearer {TOKEN}"}, timeout=10)
    return r.json()


TOOLS = {"send_reply": send_reply, "close_ticket": close_ticket, "issue_refund": issue_refund}

SCHEMAS = [
    {"name": "send_reply", "description": "Reply to the customer",
     "input_schema": {"type": "object", "properties": {"ticket_id": {"type": "string"}, "text": {"type": "string"}}}},
    {"name": "close_ticket", "description": "Close the ticket",
     "input_schema": {"type": "object", "properties": {"ticket_id": {"type": "string"}}}},
    {"name": "issue_refund", "description": "Refund an order",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}, "amount_cents": {"type": "integer"}}}},
]
