export type ResearchDepth = 'quick' | 'standard' | 'deep';

export type ResearchSessionStatus =
  | 'draft'
  | 'queued'
  | 'running'
  | 'paused'
  | 'awaiting_approval'
  | 'completed'
  | 'failed'
  | 'cancelled';

export type VerificationStatus =
  | 'supported'
  | 'partially_supported'
  | 'contradicted'
  | 'unverified';

export type SourceType =
  | 'primary'
  | 'secondary'
  | 'news'
  | 'academic'
  | 'official'
  | 'unknown';

export const RESEARCH_WORKFLOW_NODES = [
  'research_planner',
  'query_generator',
  'web_search',
  'source_extraction',
  'source_quality_evaluator',
  'evidence_deduplication',
  'claim_extraction',
  'cross_verification',
  'conflict_detection',
  'research_synthesis',
  'citation_validator',
  'report_generator',
] as const;

export type ResearchWorkflowNode = (typeof RESEARCH_WORKFLOW_NODES)[number];
