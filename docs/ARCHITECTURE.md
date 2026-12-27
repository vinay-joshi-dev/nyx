# Nyx — System Architecture

Nyx is an autonomous AI research and intelligence platform engineered as a multi-service monorepo. It combines a stateful LangGraph research orchestration engine, asynchronous Redis-backed workers, PostgreSQL + pgvector persistence, Server-Sent Events (SSE) progress streaming, and an editorial/terminal-grade Next.js web application.

## High-Level Architecture

```
+-------------------------------------------------------------------+
|                        Next.js Web App                            |
|   App Router · TypeScript Strict · TanStack Query · Recharts      |
|   Routes: /dashboard, /research/new, /research/[id],              |
|           /reports/[id], /sources, /settings                      |
+-------------------+---------------------------+-------------------+
                    | REST (JWT + HttpOnly/Bearer)| SSE (/events)
                    v                           |
+-------------------------------------------------------------------+
|                        FastAPI API Service                        |
|   Auth (Argon2 + JWT) · Ownership RBAC · Rate Limiting · SSE      |
|   Repositories · Services · Provider Config · Export (MD / PDF)   |
+-------------------+---------------------------+-------------------+
                    | Enqueue / Control         ^ Pub/Sub Events
                    v                           |
+-----------------------------------+     +-------------------------+
|         Redis Queue & Bus         |     |     PostgreSQL 16+      |
|   Job Queue (start/resume/retry)  |<--->|   Relational Data       |
|   Pub/Sub for Live Node Events    |     |   pgvector Embeddings   |
|   Rate-limit & Cache Store        |     |   LangGraph Checkpoints |
+-----------------------------------+     +-------------------------+
                    ^
                    | Consumes Jobs
+-------------------------------------------------------------------+
|                     Nyx Research Worker                           |
|   LangGraph StateGraph · 10 Specialized Research Agents           |
|   Tavily Search Adapter · SSRF-Safe Fetcher · Prompt-Injection    |
|   Guard · Embedding Deduplication · Citation Validator            |
+-------------------------------------------------------------------+
```

## Core Subsystems

### 1. LangGraph Research Workflow (`services/api/app/graphs/`)
A typed `ResearchGraphState` drives a 13-step directed graph with conditional edges, human-approval checkpoints (`interrupt_before` / pause-resume), node-level execution logging (`AgentExecution`), and persistent checkpointing (`PostgresSaver` / `AsyncPostgresSaver` in PostgreSQL, with `MemorySaver` fallback for isolated unit tests):

1. `research_planner` (Agent 1) — Decomposes the research question into objectives, subtopics, sub-questions, search strategy, and evidence requirements. Supports an optional human-approval checkpoint when `require_plan_approval` is enabled.
2. `query_generator` — Generates targeted, diverse search queries mapped to subtopics and date filters.
3. `web_search` (Agent 2) — Executes queries via a replaceable `SearchProvider` abstraction (with `TavilySearchProvider` implementation), deduplicating URLs, tracking domains, and retrying transient failures.
4. `source_extraction` (Agent 3) — Validates URLs against SSRF rules (blocking private/loopback/link-local/metadata IPs and non-HTTP schemes), checks `robots.txt` policies, strips prompt-injection patterns, and extracts title, author, publication date, clean text, and candidate claims.
5. `source_quality_evaluator` (Agent 4) — Evaluates each source transparently across authority, relevance, recency, primary vs. secondary evidence, corroboration, and content quality, explicitly surfacing scoring factors and epistemic limitations.
6. `evidence_deduplication` (Agent 5) — Uses URL canonicalization, SHA-256 content hashing, and embedding cosine similarity (via pgvector or NumPy fallback) to collapse syndicated duplicates and repeated claims without inflating corroboration counts.
7. `claim_extraction` (Agent 6) — Extracts atomic factual claims with unique IDs, evidence snippets, source links, dates, and confidence assessments.
8. `cross_verification` (Agent 7) — Performs targeted follow-up verification queries and evidence matching to classify claims as `supported`, `partially_supported`, `contradicted`, or `unverified` without fabricating support.
9. `conflict_detection` (Agent 8) — Identifies direct and nuanced disagreements across sources, preserving conflicting statements, source attributions, dates, and plausible causes of divergence.
10. `research_synthesis` (Agent 9) — Synthesizes a 10-section structured editorial research report with inline traceable citations (`[src:<id>]`) and quantitative series when supported by extracted data.
11. `citation_validator` (Agent 10) — Deterministic + LLM-as-judge verification ensuring every referenced source ID exists, URLs are recorded, and evidence snippets actually support the associated claim. On validation failure (up to bounded retries), routes back to `research_synthesis` with structured correction feedback; otherwise marks unsupported claims explicitly.
12. `report_generator` — Persists `ResearchReport`, `ReportSection` rows, structured chart payloads, and final session status.

### 2. AI Model Provider Abstraction (`services/api/app/services/llm/`)
Supports configurable providers (`google_gemini`, `openai`, `groq`, `anthropic`, and OpenAI-compatible endpoints) per workflow stage (`planning`, `query_generation`, `extraction`, `verification`, `synthesis`).
- Structured outputs via Pydantic schemas (`with_structured_output`).
- Token usage & cost accounting persisted per `AgentExecution` and `ResearchSession`.
- Encrypted/redacted API key storage (`APIKeyReference`) using Fernet symmetric encryption derived from `APP_ENCRYPTION_KEY`; keys are never returned to the frontend or written to logs.
- Missing credentials produce an explicit configuration error (`MISSING_PROVIDER_CREDENTIALS`), never fabricated results.

### 3. Security & Reliability
- **Password Hashing**: Argon2id via `argon2-cffi` / `pwdlib`.
- **Auth**: Short-lived JWT access tokens + rotating refresh tokens, ownership checks on every workspace/session/report/source query.
- **SSRF Protection**: DNS resolution + `ipaddress` inspection rejecting loopback, private, link-local, multicast, and cloud metadata ranges before and across redirects.
- **Prompt Injection Defense**: Retrieved web content is sanitized, delimited in `<untrusted_source_data>` blocks, and research agents have zero arbitrary shell/filesystem/code tools.
- **Concurrency & Persistence**: Research runs execute in the background worker (`services/api/app/workers/`), publishing structured events to Redis Pub/Sub (and persisted `AgentExecution` / `ResearchEvent` records) so SSE clients receive replay + live updates seamlessly across reconnects and worker restarts.
