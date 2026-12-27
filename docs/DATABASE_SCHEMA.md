# Nyx — Relational & Vector Database Schema

All primary keys use UUIDv4 (`UUID`). Every mutable entity tracks `created_at` and `updated_at` UTC timestamps. Access control is enforced through `user_id` and `workspace_id` ownership checks.

## Entities

1. **users (`User`)**
   - `id` (UUID PK), `email` (unique, indexed), `full_name`, `password_hash` (Argon2id), `is_active`, `role`, `created_at`, `updated_at`.
2. **workspaces (`Workspace`)**
   - `id` (UUID PK), `owner_id` (FK -> `users.id`, indexed), `name`, `slug` (unique), `description`, `created_at`, `updated_at`.
3. **user_settings (`UserSettings`)**
   - `id` (UUID PK), `user_id` (FK -> `users.id`, unique), `default_depth` (`quick|standard|deep`), `default_max_sources`, `planning_model`, `query_model`, `extraction_model`, `verification_model`, `synthesis_model`, `default_provider`, `data_retention_days`, `allow_langsmith_tracing`, `created_at`, `updated_at`.
4. **api_key_references (`APIKeyReference`)**
   - `id` (UUID PK), `user_id` (FK -> `users.id`, indexed), `provider` (`gemini|openai|groq|tavily|custom`), `label`, `encrypted_key` (Text, never serialized in API responses), `key_fingerprint` (masked last-4 chars e.g. `••••a1b2`), `is_active`, `last_used_at`, `created_at`, `updated_at`.
5. **research_sessions (`ResearchSession`)**
   - `id` (UUID PK), `workspace_id` (FK -> `workspaces.id`, indexed), `user_id` (FK -> `users.id`, indexed), `title`, `question` (Text), `depth` (`quick|standard|deep`), `max_sources` (int), `date_range_start`, `date_range_end`, `source_preferences` (JSONB), `instructions` (Text), `require_plan_approval` (bool), `status` (`draft|queued|running|paused|awaiting_approval|completed|failed|cancelled`), `current_node`, `langgraph_thread_id` (unique, indexed), `error_message`, `token_usage` (JSONB), `estimated_cost_usd` (Numeric), `started_at`, `completed_at`, `created_at`, `updated_at`.
6. **research_plans (`ResearchPlan`)**
   - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, unique), `objectives` (JSONB), `subtopics` (JSONB), `research_questions` (JSONB), `search_strategy` (JSONB), `evidence_requirements` (JSONB), `approved` (bool), `approved_at`, `created_at`, `updated_at`.
7. **research_tasks (`ResearchTask`)**
   - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, indexed), `task_type`, `query_text`, `subtopic`, `status` (`pending|running|completed|failed`), `result_count`, `error_message`, `created_at`, `updated_at`.
8. **agent_executions (`AgentExecution`)**
   - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, indexed), `node_name`, `agent_name`, `status` (`started|completed|failed|paused`), `attempt` (int), `input_summary` (JSONB), `output_summary` (JSONB), `tokens_input` (int), `tokens_output` (int), `duration_ms` (int), `error_message`, `started_at`, `completed_at`, `created_at`, `updated_at`.
9. **research_sources (`ResearchSource`)**
   - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, indexed), `user_id` (FK -> `users.id`, indexed), `url` (Text), `canonical_url` (Text, indexed), `domain` (indexed), `title`, `author`, `published_at`, `source_type` (`primary|secondary|news|academic|official|unknown`), `content_hash` (indexed), `raw_excerpt` (Text), `clean_text` (Text), `is_duplicate` (bool), `duplicate_of_id` (FK -> `research_sources.id`, nullable), `quality_score` (Float), `quality_factors` (JSONB), `quality_limitations` (Text), `robots_allowed` (bool), `retrieval_status`, `created_at`, `updated_at`.
10. **evidences (`Evidence`)**
    - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, indexed), `source_id` (FK -> `research_sources.id`, indexed), `snippet` (Text), `context_heading`, `relevance_score` (Float), `embedding` (pgvector `Vector(1536)` / JSONB fallback when pgvector unavailable), `content_hash` (indexed), `created_at`, `updated_at`.
11. **claims (`Claim`)**
    - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, indexed), `claim_code` (e.g. `CLM-001`), `claim_text` (Text), `verification_status` (`supported|partially_supported|contradicted|unverified`), `confidence` (Float), `confidence_rationale` (Text), `published_at`, `conflict_details` (JSONB), `created_at`, `updated_at`.
12. **claim_sources (`ClaimSource`)**
    - `id` (UUID PK), `claim_id` (FK -> `claims.id`, indexed), `source_id` (FK -> `research_sources.id`, indexed), `evidence_id` (FK -> `evidences.id`, nullable), `stance` (`supports|contradicts|contextualizes`), `excerpt` (Text), `created_at`, `updated_at`.
13. **research_reports (`ResearchReport`)**
    - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, unique), `user_id` (FK -> `users.id`, indexed), `title`, `executive_summary` (Text), `methodology` (Text), `limitations` (Text), `conclusions` (Text), `charts_data` (JSONB), `citation_validation_summary` (JSONB), `share_token` (unique, nullable), `is_shared` (bool), `markdown_content` (Text), `created_at`, `updated_at`.
14. **report_sections (`ReportSection`)**
    - `id` (UUID PK), `report_id` (FK -> `research_reports.id`, indexed), `section_key`, `title`, `order_index` (int), `content_markdown` (Text), `citations` (JSONB), `created_at`, `updated_at`.
15. **saved_reports (`SavedReport`)**
    - `id` (UUID PK), `user_id` (FK -> `users.id`, indexed), `report_id` (FK -> `research_reports.id`, indexed), `note`, `created_at`, `updated_at`. (Unique constraint on `(user_id, report_id)`).
16. **research_events (`ResearchEvent`)**
    - `id` (UUID PK), `session_id` (FK -> `research_sessions.id`, indexed), `sequence` (BigInt, indexed), `event_type`, `node_name`, `payload` (JSONB), `created_at`.
