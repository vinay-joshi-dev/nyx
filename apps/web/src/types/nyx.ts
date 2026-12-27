export type ResearchDepth = 'quick' | 'standard' | 'deep';
export type ReportLanguage = 'en' | 'hi';

export type SessionStatus =
  | 'draft'
  | 'queued'
  | 'running'
  | 'paused'
  | 'awaiting_approval'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  created_at: string;
}

export interface TokenResponse {
  user: User;
  workspace: Workspace | null;
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface ResearchPlan {
  id: string;
  objectives: string[];
  subtopics: string[];
  research_questions: string[];
  search_strategy: Record<string, unknown>;
  evidence_requirements: string[];
  approved: boolean;
  approved_at: string | null;
}

export interface ResearchTask {
  id: string;
  task_type: string;
  query_text: string;
  subtopic: string | null;
  status: string;
  result_count: number;
  error_message: string | null;
  created_at: string;
}

export interface AgentExecution {
  id: string;
  node_name: string;
  agent_name: string;
  status: string;
  attempt: number;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  tokens_input: number;
  tokens_output: number;
  duration_ms: number;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface EvidenceItem {
  id: string;
  source_id: string;
  snippet: string;
  context_heading: string | null;
  relevance_score: number;
  created_at: string;
}

export interface ResearchSource {
  id: string;
  session_id: string;
  url: string;
  canonical_url: string;
  domain: string;
  title: string;
  author: string | null;
  published_at: string | null;
  source_type: string;
  raw_excerpt: string;
  is_duplicate: boolean;
  duplicate_of_id: string | null;
  quality_score: number;
  quality_factors: Record<string, number>;
  quality_limitations: string;
  robots_allowed: boolean;
  retrieval_status: string;
  created_at: string;
  evidences: EvidenceItem[];
}

export interface ClaimSourceLink {
  id: string;
  source_id: string;
  evidence_id: string | null;
  stance: string;
  excerpt: string;
}

export interface ConflictItem {
  topic: string;
  statement_a: string;
  source_ids_a: string[];
  date_a?: string | null;
  statement_b: string;
  source_ids_b: string[];
  date_b?: string | null;
  possible_reasons: string;
}

export interface ResearchClaim {
  id: string;
  claim_code: string;
  claim_text: string;
  verification_status: 'supported' | 'partially_supported' | 'contradicted' | 'unverified';
  confidence: number;
  confidence_rationale: string;
  published_at: string | null;
  conflict_details: { conflicts?: ConflictItem[] };
  claim_sources: ClaimSourceLink[];
}

export interface ResearchSession {
  id: string;
  workspace_id: string;
  title: string;
  question: string;
  depth: ResearchDepth;
  report_language: ReportLanguage;
  max_sources: number;
  date_range_start: string | null;
  date_range_end: string | null;
  source_preferences: {
    preferred_domains?: string[];
    excluded_domains?: string[];
    source_types?: string[];
  };
  instructions: string | null;
  require_plan_approval: boolean;
  status: SessionStatus;
  current_node: string | null;
  error_message: string | null;
  token_usage: { tokens_input?: number; tokens_output?: number };
  estimated_cost_usd: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  report_id: string | null;
}

export interface ResearchSessionDetail extends ResearchSession {
  plan: ResearchPlan | null;
  tasks: ResearchTask[];
  executions: AgentExecution[];
  sources: ResearchSource[];
  claims: ResearchClaim[];
}

export interface ReportSection {
  id: string;
  section_key: string;
  title: string;
  order_index: number;
  content_markdown: string;
  citations: Array<{ source_id: string }>;
}

export interface ChartDataBlock {
  chart_id: string;
  title: string;
  unit: string;
  chart_type: 'bar' | 'line';
  source_ids: string[];
  data: Array<{ label: string; value: number; source_id?: string | null }>;
}

export interface ResearchReportSummary {
  id: string;
  session_id: string;
  title: string;
  language: ReportLanguage;
  executive_summary: string;
  is_shared: boolean;
  is_saved: boolean;
  created_at: string;
  updated_at: string;
}

export interface ResearchReportDetail extends ResearchReportSummary {
  active_language: ReportLanguage;
  available_languages: ReportLanguage[];
  methodology: string;
  limitations: string;
  conclusions: string;
  charts_data: ChartDataBlock[];
  citation_validation_summary: {
    passed?: boolean;
    total_citations_checked?: number;
    invalid_source_ids?: string[];
    unsupported_citations?: Array<{
      citation_source_id: string;
      claim_excerpt: string;
      reason: string;
    }>;
  };
  share_token: string | null;
  markdown_content: string;
  sections: ReportSection[];
  sources: ResearchSource[];
  claims: ResearchClaim[];
}

export interface SourceDetail extends ResearchSource {
  associated_reports: Array<{ id: string; title: string }>;
  associated_claims: ResearchClaim[];
}

export interface UserSettings {
  default_depth: ResearchDepth;
  default_report_language: ReportLanguage;
  default_max_sources: number;
  default_provider: string;
  planning_model: string;
  query_model: string;
  extraction_model: string;
  verification_model: string;
  synthesis_model: string;
  data_retention_days: number;
  allow_langsmith_tracing: boolean;
}

export interface APIKeyRef {
  id: string;
  provider: string;
  label: string;
  key_fingerprint: string;
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
}

export interface SettingsOverview {
  email: string;
  full_name: string;
  settings: UserSettings;
  api_keys: APIKeyRef[];
  usage: {
    total_sessions: number;
    tokens_input: number;
    tokens_output: number;
    estimated_cost_usd: number;
  };
}

export interface DashboardData {
  total_completed_reports: number;
  research_in_progress: number;
  saved_reports_count: number;
  total_sources_collected: number;
  recent_sessions: ResearchSession[];
  saved_reports: ResearchReportSummary[];
  recent_sources: ResearchSource[];
  usage: {
    total_sessions: number;
    tokens_input: number;
    tokens_output: number;
    estimated_cost_usd: number;
  };
}

export interface ResearchSSEEvent {
  id: string;
  session_id: string;
  sequence: number;
  event_type: string;
  node_name: string | null;
  payload: Record<string, unknown>;
  created_at: string;
}
