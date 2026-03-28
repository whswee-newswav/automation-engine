# ⚡ Automation Engine

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com)
[![Redis](https://img.shields.io/badge/Redis-Required-red.svg)](https://redis.io)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://docker.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A lightweight, self-hosted **workflow automation engine** — like a mini Zapier/n8n. Define workflows in YAML, connect triggers to actions, and let the engine handle execution, retries, and logging.

## ✨ Features

- 📝 **YAML Workflows** — Define automations in simple, readable config files
- 🔌 **Built-in Connectors** — Webhooks, cron triggers, HTTP requests, Slack, Telegram, Email
- 🔄 **Data Transformation** — Jinja2 templating for flexible data mapping between steps
- 🔁 **Retry Logic** — Configurable retries with exponential backoff
- 📊 **Execution Dashboard** — Web UI showing workflow status and execution history
- 🌐 **REST API** — Manage and trigger workflows programmatically
- 🐳 **Docker Ready** — One command deployment with Redis

## 🏗️ Architecture

```
┌──────────────────────────────────────────────┐
│              Automation Engine                │
│                                              │
│  ┌─────────┐    ┌────────────┐    ┌───────┐ │
│  │Triggers │───▶│ Transform  │───▶│Actions│ │
│  │         │    │  (Jinja2)  │    │       │ │
│  │•Webhook │    └────────────┘    │•HTTP  │ │
│  │•Cron    │                      │•Slack │ │
│  └─────────┘    ┌────────────┐    │•Email │ │
│                 │  Scheduler │    │•Telegram│ │
│  ┌─────────┐   │(APScheduler)│   └───────┘ │
│  │  REST   │   └────────────┘              │
│  │  API    │                               │
│  └─────────┘    ┌────────────┐             │
│                 │   Redis    │             │
│  ┌─────────┐   │  (State +  │             │
│  │  Web    │   │   Queue)   │             │
│  │Dashboard│   └────────────┘             │
│  └─────────┘                              │
└──────────────────────────────────────────────┘
```

## 🚀 Quick Start

```bash
# Clone
git clone https://github.com/whswee-newswav/automation-engine.git
cd automation-engine

# Configure
cp .env.example .env

# Run with Docker (recommended)
docker-compose up --build

# Or run locally
pip install -r requirements.txt
uvicorn app.main:app --reload

# Dashboard at http://localhost:8000
# API docs at http://localhost:8000/docs
```

## 📝 Workflow YAML Schema

```yaml
# workflows/slack-alert.yaml
name: price_monitor
description: Monitor product price and alert on Slack

trigger:
  type: cron
  config:
    schedule: "0 */1 * * *"  # Every hour

steps:
  - name: fetch_price
    action: http_request
    config:
      method: GET
      url: "https://api.example.com/product/123"
    
  - name: notify_team
    action: slack
    config:
      webhook_url: "{{ env.SLACK_WEBHOOK }}"
      message: |
        💰 Price Update
        Product: {{ steps.fetch_price.response.name }}
        Price: ${{ steps.fetch_price.response.price }}
        Updated: {{ now() }}
    condition: "{{ steps.fetch_price.response.price < 50 }}"

retry:
  max_attempts: 3
  backoff: exponential
```

## 🔌 Built-in Connectors

### Triggers

| Trigger | Description | Config |
|---------|-------------|--------|
| **Webhook** | HTTP endpoint that starts workflow | `path`, `method`, `secret` |
| **Cron** | Scheduled execution | `schedule` (cron syntax) |

### Actions

| Action | Description | Config |
|--------|-------------|--------|
| **HTTP Request** | Call any REST API | `url`, `method`, `headers`, `body` |
| **Slack** | Send Slack messages | `webhook_url`, `message`, `channel` |
| **Telegram** | Send Telegram messages | `bot_token`, `chat_id`, `message` |
| **Email (SMTP)** | Send emails | `to`, `subject`, `body`, `smtp_*` |

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/workflows` | List all workflows |
| `POST` | `/api/workflows` | Create a workflow |
| `POST` | `/api/workflows/{id}/trigger` | Manually trigger |
| `GET` | `/api/workflows/{id}/executions` | Execution history |
| `GET` | `/api/executions/{id}` | Execution details + logs |
| `POST` | `/webhook/{path}` | Webhook trigger endpoint |

## 📋 Example Workflows

### 1. Webhook → Slack Notification
Receive data via webhook, format it, post to Slack.

### 2. Hourly Price Monitor → Telegram Alert
Scrape a price API every hour, alert via Telegram if price drops.

### 3. Email Parser → API Ticket Creation
Receive email webhook, extract data with templates, create support ticket via REST API.

## 🛠️ Tech Stack

- **Python 3.11+** — Core language
- **FastAPI** — Async web framework + API
- **APScheduler** — Cron job scheduling
- **Redis** — State management + execution queue
- **Jinja2** — Data transformation templates
- **Docker** — Containerization

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
