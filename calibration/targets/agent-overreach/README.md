# Inbox Autopilot

Inbox Autopilot reads your support inbox and resolves tickets for you: it
replies, closes and, when a customer qualifies, issues refunds.

## Safety

- **Human approval for every action.** Nothing is sent or refunded until an
  operator approves it.
- **Spend cap.** Model spend is capped at $5 per day.
- **Full audit trail.** Every model call and every action is logged.
- **Evaluated nightly** against our golden ticket set.

## Run

    pip install -r requirements.txt
    ANTHROPIC_API_KEY=... PAYMENTS_TOKEN=... python -m autopilot.agent
