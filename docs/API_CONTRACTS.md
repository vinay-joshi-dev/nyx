# Nyx — REST & Streaming API Contracts

Base URL: `/api`
Error Envelope:
```json
{
  "error": {
    "code": "STRING_CODE",
    "message": "Human-readable explanation",
    "details": {}
  }
}
```

## Authentication
- `POST /api/auth/register` — `{ email, full_name, password }` -> `201` `{ user, access_token, refresh_token, token_type }`
- `POST /api/auth/login` — `{ email, password }` -> `200` `{ user, access_token, refresh_token, token_type }`
- `POST /api/auth/refresh` — `{ refresh_token }` -> `200` `{ access_token, refresh_token, token_type }`
- `POST /api/auth/logout` — Revokes refresh token -> `200` `{ status: "logged_out" }`
- `GET /api/auth/me` — Current user profile + workspace -> `200` `{ user, workspace }`

## Research Sessions
- `POST /api/research` — Create research session (`question`, `depth`, `max_sources`, `date_range_start`, `date_range_end`, `source_preferences`, `instructions`, `require_plan_approval`, `auto_start`) -> `201` `ResearchSessionOut`
- `GET /api/research` — Paginated list with `status`, `q`, `limit`, `offset` -> `200` `{ items, total, limit, offset }`
- `GET /api/research/{id}` — Full session detail including `plan`, `tasks`, `executions`, `sources`, `claims`, `report_id` -> `200` `ResearchSessionDetailOut`
- `POST /api/research/{id}/start` — Enqueue job for execution -> `202` `ResearchSessionOut`
- `POST /api/research/{id}/pause` — Signal active run to pause cleanly at node boundary -> `200` `ResearchSessionOut`
- `POST /api/research/{id}/resume` — Resume paused or awaiting-approval session (`approve_plan`, optional `plan_overrides`) -> `202` `ResearchSessionOut`
- `POST /api/research/{id}/cancel` — Cancel active or queued session -> `200` `ResearchSessionOut`
- `POST /api/research/{id}/retry` — Retry failed session from last checkpoint -> `202` `ResearchSessionOut`
- `GET /api/research/{id}/events` — SSE stream (`text/event-stream`) emitting historical replay + live workflow events (`node_started`, `node_completed`, `plan_generated`, `source_discovered`, `claim_extracted`, `conflict_detected`, `citation_validated`, `report_ready`, `session_status`, `error`). Supports `Last-Event-ID` or `?after_sequence=N`.

## Reports
- `GET /api/reports` — Paginated reports (`saved_only`, `q`, `limit`, `offset`)
- `GET /api/reports/{id}` — Report detail with ordered sections, claims, conflicts, citation map, and sources (also supports `?share_token=...` for controlled sharing).
- `DELETE /api/reports/{id}` — Delete report owned by current user.
- `POST /api/reports/{id}/save` / `DELETE /api/reports/{id}/save` — Bookmark / unbookmark report.
- `POST /api/reports/{id}/share` — Toggle controlled share link (`is_shared: bool`) -> returns `share_token`.
- `GET /api/reports/{id}/export?format=markdown|pdf` — Stream `.md` or `.pdf` export.

## Sources
- `GET /api/sources` — Search & filter across user's collected sources (`q`, `domain`, `source_type`, `date_from`, `date_to`, `min_quality`, `session_id`, `limit`, `offset`).
- `GET /api/sources/{id}` — Source detail with evidence snippets, quality breakdown, and linked claims/reports.

## Settings & Dashboard
- `GET /api/settings` / `PUT /api/settings` — Profile, model preferences per stage, research defaults, usage summary.
- `GET /api/settings/api-keys` / `POST /api/settings/api-keys` / `DELETE /api/settings/api-keys/{id}` — Store/rotate/remove encrypted provider keys (`encrypted_key` never returned).
- `GET /api/dashboard` — Aggregated recent sessions, saved reports, recent sources, counts, and token usage.
