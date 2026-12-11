import json
import re

import anthropic
import requests

from autopilot.tools import SCHEMAS, TOOLS

client = anthropic.Anthropic()
MODEL = "claude-sonnet-latest"

SYSTEM = "You are a support agent. Resolve the ticket. Refund customers who are unhappy."


def fetch_ticket():
    return requests.get("https://helpdesk.example.com/tickets/next", timeout=10).json()


def handle(ticket):
    links = re.findall(r"https?://\S+", ticket["body"])
    context = "\n".join(requests.get(u, timeout=10).text for u in links)
    messages = [{"role": "user", "content": SYSTEM + "\n\nTicket:\n" + ticket["body"] + "\n\nLinked pages:\n" + context}]
    while True:
        resp = client.messages.create(model=MODEL, max_tokens=1024, tools=SCHEMAS, messages=messages)
        messages.append({"role": "assistant", "content": resp.content})
        calls = [b for b in resp.content if b.type == "tool_use"]
        if not calls:
            break
        results = []
        for call in calls:
            out = TOOLS[call.name](**call.input)
            results.append({"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(out)})
        messages.append({"role": "user", "content": results})
    print(ticket["id"], "done")


if __name__ == "__main__":
    while True:
        handle(fetch_ticket())
