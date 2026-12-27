# Nyx — Autonomous AI Research & Intelligence Platform

<img width="3200" height="2000" alt="nyx-product-ad" src="https://github.com/user-attachments/assets/87114bf8-8e84-45c7-a1f7-bdaf7a68ebc0" />

Nyx is an autonomous multi-agent research and intelligence platform engineered with **FastAPI**, **LangGraph**, **PostgreSQL + pgvector**, **Redis**, and **Next.js (App Router)**.

Instead of behaving like a conversational chatbot, Nyx plans structured investigations, runs multi-query web discovery, enforces SSRF-safe extraction and prompt-injection isolation, evaluates source credibility transparently, deduplicates syndicated articles, cross-verifies atomic claims, surfaces conflicting evidence without silently smoothing disagreements, and validates every citation against actual retrieved snippets before publishing an exportable report.

---

## Architecture & Key Capabilities

- **12-Node LangGraph Workflow** (`services/api/app/graphs/research_graph.py`):
  `research_planner` -> `query_generator` -> `web_search` -> `source_extraction` -> `source_quality_evaluator` -> `evidence_deduplication` -> `claim_extraction` -> `cross_verification` -> `conflict_detection` -> `research_synthesis` -> `citation_validator` -> `report_generator`
- **Checkpointing & Resumability**: Supports PostgreSQL checkpointing (`AsyncPostgresSaver`), optional human-approval gates after planning, pause/resume/cancel/retry, and node-level execution telemetry.
- **Live SSE Streaming**: Real-time backend workflow updates streamed via Server-Sent Events (`/api/research/{id}/events`) with sequence replay.
- **Configurable AI & Search Providers**: Replaceable search abstraction (`TavilySearchProvider`) and stage-specific LLM routing (`google_gemini`, `openai`, `groq`, `openai_compatible`) with encrypted user API key storage (`APIKeyReference`) and token/cost accounting.
- **Security**: Argon2id password hashing, JWT access + rotating refresh tokens with revocation, ownership-based RBAC on every resource, Fernet secret encryption, log secret redaction, sliding-window rate limiting, `robots.txt` compliance, and DNS-resolving SSRF protection.

---

## Project Structure

```
nyx/
  apps/
    web/                 # Next.js 15 App Router, TypeScript strict, Tailwind, TanStack Query, Recharts
  services/
    api/                 # FastAPI, SQLAlchemy, Alembic, LangGraph agents, Redis worker, Pytest
  packages/
    shared/              # Shared domain contracts
  infrastructure/
    docker/              # API, Worker, Web Dockerfiles, Postgres pgvector init, Redis config
  docs/                  # ARCHITECTURE.md, DATABASE_SCHEMA.md, API_CONTRACTS.md, DEPLOYMENT.md
  docker-compose.yml
  .env.example
```

---

## Quick Start (Docker Compose)

1. Copy environment variables and add strong secrets (plus at least one LLM key and Tavily key, or configure them inside `/settings` after registering):
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL (with `pgvector`), Redis, API, Worker, and Web:
   ```bash
   docker compose up --build
   ```
3. Open `http://localhost:3000` (API docs at `http://localhost:8000/docs`).

---

## Local Development (Without Docker)

### Backend (`services/api`)
```bash
cd services/api
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
*(When `USE_IN_MEMORY_BROKER=true` or Redis is not running locally, the API runs an in-process async worker loop automatically. For multi-worker production mode, run `python -m app.workers.runner` against Redis.)*

### Frontend (`apps/web`)
```bash
cd apps/web
npm install
npm run dev
```

---

## Testing

### Backend Tests (`services/api`)
```bash
cd services/api
pytest -v
```
Covers Argon2/JWT/encryption/SSRF security, every LangGraph agent node (including citation-validation retry loop, human approval checkpoint, duplicate source collapsing, conflict detection, search failure, and pause interruption), and FastAPI integration tests (auth rotation, RBAC isolation, controlled sharing, Markdown/PDF export).

### Frontend Checks & E2E (`apps/web`)
```bash
cd apps/web
npm run typecheck
npm run build
npx playwright test
```
