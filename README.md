# Solar AI Receptionist / Lead Automation System

This is a starter system for a **solar company AI receptionist + assistant**.

## What it does

When a new lead is posted to the API, the system automatically:

1. stores the lead
2. scores and qualifies the lead
3. tags the lead as **hot / warm / cold / dead**
4. creates follow-up automations
5. sends or queues:
   - instant acknowledgment SMS
   - instant acknowledgment email
   - follow-up SMS
   - internal call tasks
   - nurture emails

It is built so you can plug it into:
- website forms
- Facebook lead ads
- landing pages
- Zapier / Make / n8n
- GoHighLevel / CRM webhooks

## Project structure

```text
solar_ai_system/
  app/
    main.py
    config.py
    db.py
    models.py
    schemas.py
    automation.py
    notifications.py
  requirements.txt
  .env.example
```

## Quick start

### 1) Create virtual environment

```bash
python -m venv .venv
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate   # Windows
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Copy env file

```bash
cp .env.example .env
```

### 4) Run the API

```bash
uvicorn app.main:app --reload
```

Open docs at:

```text
http://127.0.0.1:8000/docs
```

## Example lead payload

```json
{
  "full_name": "John Ramirez",
  "phone": "+12135551212",
  "email": "john@example.com",
  "address": "123 Main St",
  "city": "Los Angeles",
  "state": "CA",
  "zip_code": "90057",
  "source": "facebook_lead_form",
  "utility_provider": "Southern California Edison",
  "average_bill": 212,
  "homeowner": true,
  "shade_status": "no_shade",
  "roof_type": "composite",
  "wants_battery": true,
  "appointment_preference": "Weekday evenings",
  "notes": "Interested in reducing summer bills"
}
```

## Create a lead

```bash
curl -X POST http://127.0.0.1:8000/leads \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "John Ramirez",
    "phone": "+12135551212",
    "email": "john@example.com",
    "address": "123 Main St",
    "city": "Los Angeles",
    "state": "CA",
    "zip_code": "90057",
    "source": "facebook_lead_form",
    "utility_provider": "Southern California Edison",
    "average_bill": 212,
    "homeowner": true,
    "shade_status": "no_shade",
    "roof_type": "composite",
    "wants_battery": true,
    "appointment_preference": "Weekday evenings",
    "notes": "Interested in reducing summer bills"
  }'
```

## Process queued automations manually

The scheduler runs automatically every 60 seconds by default, but you can also force a run:

```bash
curl -X POST http://127.0.0.1:8000/automation/process-due
```

## Real integrations

By default, notifications are written to the console so you can test safely.

To make it real:

- add **Twilio** credentials for SMS
- add **SMTP** credentials for email
- connect your lead source to `POST /leads`

## Suggested next upgrades

- add calendar booking integration (Google Calendar / Cal.com)
- add CRM sync (HubSpot, Salesforce, GoHighLevel)
- add LLM-generated custom replies for inbound texts and emails
- add no-show reminders and reactivation campaigns
- add quoting / proposal status updates
- add user roles and dashboard auth
- move from SQLite to Postgres in production

## Production note

This is a strong starter build for one company or MVP use.

For heavier production use, upgrade to:
- Postgres
- Redis / Celery or a managed queue
- a real auth layer
- webhook signature validation
- structured logging and retry policies
