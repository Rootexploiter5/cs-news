# Sentinel AI — Autonomous Threat Intelligence Platform

> **Decoupled cybersecurity intelligence pipeline**: Automated 24-hour rolling RSS ingestion, LLM-based structured extraction (`google-genai`), 768-dimensional vector embeddings stored in PostgreSQL with `pgvector`, real-time Discord/Telegram alerting, and a ChatGPT-style Next.js analytical command center.

---

## 1. Executive Summary

Sentinel AI continuously ingests global cybersecurity feeds on a 15-minute loop, maintains a **rolling 24-hour day-by-day window** (auto-purging stale reports), extracts tactical metadata (CVEs, threat actors, severity scores 1–10), indexes 768-dimensional vector embeddings in PostgreSQL (`pgvector`), dispatches critical-severity webhook alerts, and exposes an AI-driven Retrieval-Augmented Generation (RAG) analyst UI.

---

## 2. Global Directory Structure

```text
cs-news/
├── docker-compose.yml       # Orchestrates PostgreSQL (pgvector), Worker, and Web App
├── .env.example             # Environment variable template (API keys, Webhooks, Auth)
├── .env                     # Local environment config (ignored by Git)
├── .gitignore               # Exclusions for secrets, builds, caches, and volumes
├── README.md                # Architecture, API Reference, & Operations Guide
├── db/
│   └── init.sql             # PostgreSQL schema, pgvector HNSW index, alert_sent tracking
├── worker/                  # Python Intelligence Ingestion & Alert Daemon
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py              # 15-min polling loop, 24h purge, and alert dispatch queue
│   ├── fetcher.py           # Timezone-safe RSS parsing (BleepingComputer, THN, CISA)
│   ├── ai_pipeline.py       # Google GenAI extraction & embeddings (+ heuristic fallback)
│   ├── db_client.py         # PostgreSQL client, deduplication, purge & alert tracking
│   ├── alerts.py            # Discord & Telegram alert dispatchers
│   └── tests/
│       └── test_worker.py   # Pytest unit tests for extraction, parsing & gating
└── web/                     # Next.js 14 Presentation & RAG Interface
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── app/
        │   ├── page.tsx     # ChatGPT-style workspace + Threat Feed + Access Gate
        │   ├── error.tsx    # App Router error boundary -> /api/errors
        │   ├── global-error.tsx
        │   └── api/
        │       ├── auth/    # Optional SENTINEL_ACCESS_KEY session cookie endpoint
        │       ├── chat/    # pgvector cosine similarity RAG endpoint (rate-limited)
        │       ├── errors/  # Client error reporting sink
        │       └── feed/    # Filtered 24h feed + aggregate threat stats
        ├── components/      # ChatGPTView, Sidebar, Navbar, ThreatFeedView, ThreatCard, ThreatDetailModal
        ├── lib/
        │   ├── db.ts        # PostgreSQL connection pool
        │   ├── errorTracker.ts # Structured error logging + Discord crash monitor
        │   ├── security.ts  # Rate limiting & constant-time access key verification
        │   └── severity.ts  # Shared severity badges & CVSS display tiers
        └── types/           # TypeScript interfaces for ThreatArticles & ChatSessions
```

---

## 3. End-to-End Execution Flow

```mermaid
sequenceDiagram
    autonumber
    participant Feed as RSS Feeds (BleepingComputer, THN, CISA)
    participant Worker as Python Worker (worker/)
    participant DB as PostgreSQL + pgvector
    participant LLM as Google Gemini / Embeddings
    participant Webhook as Discord / Telegram
    participant Analyst as Security Analyst (web/)

    loop Every 15 Minutes
        Worker->>DB: Purge articles older than RETENTION_HOURS (24h)
        Worker->>Feed: Fetch articles published within last 24h
        Worker->>DB: Check source_url deduplication
        alt URL is novel
            Worker->>LLM: Extract JSON (Severity, Threat Actor, CVEs, Summary)
            Worker->>LLM: Generate 768-dim vector embedding
            Worker->>DB: INSERT threat_article (alert_sent = FALSE)
        end
        Worker->>DB: Fetch pending alerts (severity >= 8 AND alert_sent = FALSE)
        opt Pending Critical Alerts Exist
            Worker->>Webhook: Dispatch rich alert embed / HTML message
            Worker->>DB: UPDATE alert_sent = TRUE
        end
    end

    Analyst->>Analyst: Open UI (http://localhost:3000)
    Analyst->>DB: Filter today's feed or view full dossier in-UI
    Analyst->>LLM: Ask RAG Analyst -> Embed query -> Cosine similarity search (LIMIT 5)
```

---

## 4. Database Layer (`db/`)

PostgreSQL 16 + `pgvector`:

| Column | Type | Purpose |
| :--- | :--- | :--- |
| `id` | `UUID` | Primary key. |
| `source_url` | `TEXT` | Original article URL (`UNIQUE` constraint for deduplication). |
| `title` | `TEXT` | Article headline. |
| `summary` | `TEXT` | AI/heuristic executive summary. |
| `content` | `TEXT` | Full cleaned article body for in-UI reading. |
| `threat_actor` | `TEXT` | Extracted actor/APT name (`Unknown` if unattributed). |
| `severity` | `INTEGER` | Severity rating (`1–10`). |
| `cve_list` | `JSONB` | Array of extracted CVE identifiers. |
| `embedding` | `VECTOR(768)` | 768-dim HNSW-indexed vector (`vector_cosine_ops`). |
| `source` | `TEXT` | Intelligence feed name. |
| `alert_sent` | `BOOLEAN` | Ensures reliable, once-only webhook delivery for severity $\ge 8$. |
| `published_at` | `TIMESTAMPTZ` | UTC publication timestamp (used for 24h retention purging). |

---

## 5. Quickstart & Configuration

### Prerequisites
- Docker and Docker Compose
- *(Optional)* Google Gemini API key (`GEMINI_API_KEY`) — without a key, Sentinel AI runs cleanly in deterministic heuristic + local synthesis fallback mode.

### Setup
```bash
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD, optional GEMINI_API_KEY, DISCORD_WEBHOOK_URL,
# TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID, and optional SENTINEL_ACCESS_KEY
docker compose up --build -d
```

### Exposed Services
- **Web UI & API:** `http://localhost:3000`
- **PostgreSQL (`sentinel_db`):** `127.0.0.1:5433` (mapped from container port `5432` to avoid host Postgres conflicts)

### Optional Security & Error Tracking
- **Access Control:** Set `SENTINEL_ACCESS_KEY` in `.env` to protect `/api/feed`, `/api/chat`, and the web UI behind an `HttpOnly` session cookie / `Bearer` token. Leave empty for open local access.
- **Rate Limiting:** `POST /api/chat` (20 req/min/IP) and `GET /api/feed` (60 req/min/IP) enforce sliding-window IP throttling.
- **Error Tracking:** Server and React boundary errors are logged as structured JSON and forwarded (with 5-minute deduplication) to `DISCORD_WEBHOOK_URL` if configured.

---

## 6. Verification Commands

```bash
# Container health & logs
docker compose ps
docker compose logs -f worker
docker compose logs -f web

# Run worker unit tests
docker exec sentinel_worker pytest -v tests/test_worker.py
```

---

## 7. Cloud Automation (Daily 10:00 AM IST via GitHub Actions)

To receive the **10:00 AM IST** Discord briefing even when your PC is powered off, [.github/workflows/daily-discord-digest.yml](.github/workflows/daily-discord-digest.yml) runs `worker/daily_digest_once.py` every day at `04:30 UTC` (`10:00 AM IST`).

In your GitHub repository **Settings → Secrets and variables → Actions**, add:
- `DISCORD_WEBHOOK_URL` *(required)*
- `GEMINI_API_KEY` *(optional — falls back to heuristic scoring if omitted)*
