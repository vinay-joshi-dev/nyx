'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Circle,
  ExternalLink,
  Pause,
  Play,
  RotateCcw,
  Square,
} from 'lucide-react';
import { AppShell } from '@/components/layout/AppShell';
import { Button, ErrorBanner, Panel, StatusTag, cn } from '@/components/ui/primitives';
import { useResearchStream } from '@/hooks/useResearchStream';
import { apiFetch } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type {
  ResearchReportSummary,
  ResearchSession,
  ResearchSessionDetail,
  ResearchSource,
} from '@/types/nyx';

const WORKFLOW_NODES: Array<{ key: string; label: string }> = [
  { key: 'research_planner', label: 'Research Planner' },
  { key: 'query_generator', label: 'Query Generator' },
  { key: 'web_search', label: 'Web Search Agent' },
  { key: 'source_extraction', label: 'Source Extraction' },
  { key: 'source_quality_evaluator', label: 'Quality Evaluator' },
  { key: 'evidence_deduplication', label: 'Deduplication' },
  { key: 'claim_extraction', label: 'Claim Extraction' },
  { key: 'cross_verification', label: 'Cross-Verification' },
  { key: 'conflict_detection', label: 'Conflict Detection' },
  { key: 'research_synthesis', label: 'Research Synthesis' },
  { key: 'citation_validator', label: 'Citation Validator' },
  { key: 'report_generator', label: 'Report Generator' },
];

export default function ResearchWorkspacePage() {
  const params = useParams<{ id: string }>();
  const sessionId = params.id;
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [selectedSourceId, setSelectedSourceId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const { data: session, isLoading, error } = useQuery({
    queryKey: ['research', sessionId],
    queryFn: () => apiFetch<ResearchSessionDetail>(`/api/research/${sessionId}`),
    enabled: Boolean(user && sessionId),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st && ['queued', 'running'].includes(st) ? 4000 : false;
    },
  });

  const { data: recentSessions } = useQuery({
    queryKey: ['research-sidebar'],
    queryFn: () => apiFetch<{ items: ResearchSession[] }>('/api/research?limit=8'),
    enabled: Boolean(user),
  });

  const { data: savedReports } = useQuery({
    queryKey: ['saved-reports-sidebar'],
    queryFn: () => apiFetch<{ items: ResearchReportSummary[] }>('/api/reports?saved_only=true&limit=5'),
    enabled: Boolean(user),
  });

  const streamActive = Boolean(session && !['draft'].includes(session.status));
  const { events, connected } = useResearchStream(sessionId, streamActive);

  const controlMutation = useMutation({
    mutationFn: async ({
      action,
      body,
    }: {
      action: 'start' | 'pause' | 'resume' | 'cancel' | 'retry';
      body?: Record<string, unknown>;
    }) => {
      setActionError(null);
      return apiFetch<ResearchSession>(`/api/research/${sessionId}/${action}`, {
        method: 'POST',
        body: body ? JSON.stringify(body) : undefined,
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['research', sessionId] });
      void queryClient.invalidateQueries({ queryKey: ['research-sidebar'] });
    },
    onError: (err: Error) => {
      setActionError(err.message);
    },
  });

  const completedNodes = useMemo(() => {
    const map = new Map<string, string>();
    for (const ex of session?.executions ?? []) {
      map.set(ex.node_name, ex.status);
    }
    return map;
  }, [session?.executions]);

  const activeSource: ResearchSource | undefined = useMemo(() => {
    if (!session?.sources.length) return undefined;
    return session.sources.find((s) => s.id === selectedSourceId) ?? session.sources[0];
  }, [session?.sources, selectedSourceId]);

  const detectedConflicts = useMemo(() => {
    for (const clm of session?.claims ?? []) {
      if (clm.conflict_details?.conflicts?.length) {
        return clm.conflict_details.conflicts;
      }
    }
    return [];
  }, [session?.claims]);

  return (
    <AppShell>
      {error ? <ErrorBanner message={error.message} /> : null}
      {actionError ? <div className="mb-3"><ErrorBanner message={actionError} /></div> : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* LEFT SIDEBAR: Sessions, Saved Reports & Live Node Stepper */}
        <aside className="lg:col-span-3 space-y-4">
          <Panel className="p-3.5">
            <div className="flex items-center justify-between mb-2.5">
              <span className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                Workflow Pipeline
              </span>
              <span
                className={cn(
                  'font-mono text-[10px] uppercase',
                  connected ? 'text-nyx-accent' : 'text-nyx-muted'
                )}
              >
                {connected ? 'SSE LIVE' : 'STANDBY'}
              </span>
            </div>
            <div className="space-y-1.5">
              {WORKFLOW_NODES.map((node) => {
                const execStatus = completedNodes.get(node.key);
                const isCurrent = session?.current_node === node.key && session.status === 'running';
                return (
                  <div
                    key={node.key}
                    className={cn(
                      'flex items-center justify-between px-2 py-1 text-xs rounded-[2px]',
                      isCurrent && 'bg-nyx-accent-soft text-nyx-accent font-medium'
                    )}
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      {execStatus === 'completed' ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-nyx-accent shrink-0" />
                      ) : isCurrent ? (
                        <Activity className="h-3.5 w-3.5 text-nyx-accent shrink-0 animate-pulse" />
                      ) : (
                        <Circle className="h-3 w-3 text-nyx-border shrink-0" />
                      )}
                      <span className="truncate">{node.label}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </Panel>

          <Panel className="p-3.5">
            <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted mb-2">
              Recent Sessions
            </p>
            <div className="space-y-1">
              {(recentSessions?.items ?? []).map((item) => (
                <Link
                  key={item.id}
                  href={`/research/${item.id}`}
                  className={cn(
                    'block px-2 py-1.5 text-xs rounded-[2px] truncate',
                    item.id === sessionId
                      ? 'bg-nyx-subtle font-medium text-nyx-text'
                      : 'text-nyx-muted hover:bg-nyx-subtle/50 hover:text-nyx-text'
                  )}
                >
                  {item.title}
                </Link>
              ))}
            </div>
          </Panel>

          <Panel className="p-3.5">
            <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted mb-2">
              Saved Reports
            </p>
            {!savedReports?.items.length ? (
              <p className="text-xs text-nyx-muted">No saved reports.</p>
            ) : (
              <div className="space-y-1">
                {savedReports.items.map((rep) => (
                  <Link
                    key={rep.id}
                    href={`/reports/${rep.id}`}
                    className="block px-2 py-1.5 text-xs text-nyx-muted hover:text-nyx-text hover:bg-nyx-subtle/50 rounded-[2px] truncate"
                  >
                    {rep.title}
                  </Link>
                ))}
              </div>
            )}
          </Panel>
        </aside>

        {/* MAIN WORKSPACE: Question, Controls, Plan, Live Events, Claims, Conflicts */}
        <section className="lg:col-span-5 space-y-4">
          <Panel className="p-5">
            {isLoading || !session ? (
              <p className="font-mono text-xs text-nyx-muted">Loading session state...</p>
            ) : (
              <>
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <StatusTag status={session.status} />
                    <span className="font-mono text-[11px] text-nyx-muted uppercase">
                      {session.depth} · {session.sources.length} sources · {session.claims.length} claims
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-nyx-muted">
                    ${Number(session.estimated_cost_usd ?? 0).toFixed(4)}
                  </span>
                </div>

                <h1 className="mt-3 font-serif text-2xl font-medium leading-snug text-nyx-text">
                  {session.title}
                </h1>
                <p className="mt-1.5 text-xs text-nyx-muted leading-relaxed">{session.question}</p>

                {session.error_message ? (
                  <div className="mt-3">
                    <ErrorBanner message={session.error_message} />
                  </div>
                ) : null}

                <div className="mt-4 pt-3 border-t border-nyx-border flex flex-wrap items-center gap-2">
                  {session.status === 'draft' ? (
                    <Button
                      size="sm"
                      onClick={() => controlMutation.mutate({ action: 'start' })}
                      disabled={controlMutation.isPending}
                    >
                      <Play className="h-3.5 w-3.5" />
                      Start research
                    </Button>
                  ) : null}
                  {['running', 'queued'].includes(session.status) ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => controlMutation.mutate({ action: 'pause' })}
                    >
                      <Pause className="h-3.5 w-3.5" />
                      Pause
                    </Button>
                  ) : null}
                  {session.status === 'awaiting_approval' ? (
                    <Button
                      size="sm"
                      onClick={() =>
                        controlMutation.mutate({ action: 'resume', body: { approve_plan: true } })
                      }
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve plan & continue
                    </Button>
                  ) : null}
                  {session.status === 'paused' ? (
                    <Button
                      size="sm"
                      onClick={() =>
                        controlMutation.mutate({ action: 'resume', body: { approve_plan: true } })
                      }
                    >
                      <Play className="h-3.5 w-3.5" />
                      Resume
                    </Button>
                  ) : null}
                  {['failed', 'cancelled'].includes(session.status) ? (
                    <Button
                      size="sm"
                      onClick={() => controlMutation.mutate({ action: 'retry' })}
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Retry from checkpoint
                    </Button>
                  ) : null}
                  {['queued', 'running', 'paused', 'awaiting_approval'].includes(session.status) ? (
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => controlMutation.mutate({ action: 'cancel' })}
                    >
                      <Square className="h-3 w-3" />
                      Cancel
                    </Button>
                  ) : null}
                  {session.report_id ? (
                    <Link href={`/reports/${session.report_id}`} className="ml-auto">
                      <Button size="sm">
                        Open Full Report
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  ) : null}
                </div>
              </>
            )}
          </Panel>

          {/* Research Plan */}
          {session?.plan ? (
            <Panel className="p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                  Research Plan
                </h2>
                <span className="font-mono text-[11px] text-nyx-accent">
                  {session.plan.approved ? 'APPROVED' : 'AWAITING APPROVAL'}
                </span>
              </div>
              <div>
                <p className="text-xs font-medium mb-1">Objectives</p>
                <ul className="list-disc pl-4 space-y-1 text-xs text-nyx-muted">
                  {session.plan.objectives.map((obj) => (
                    <li key={obj}>{obj}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="text-xs font-medium mb-1">Subtopics</p>
                <div className="flex flex-wrap gap-1.5">
                  {session.plan.subtopics.map((sub) => (
                    <span
                      key={sub}
                      className="border border-nyx-border bg-nyx-subtle px-2 py-0.5 text-[11px] rounded-[2px]"
                    >
                      {sub}
                    </span>
                  ))}
                </div>
              </div>
            </Panel>
          ) : null}

          {/* Live Execution Event Stream */}
          <Panel className="p-4">
            <h2 className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted mb-2.5">
              Live Execution Telemetry
            </h2>
            {!events.length && !(session?.executions.length ?? 0) ? (
              <p className="text-xs text-nyx-muted">Waiting for worker execution events...</p>
            ) : (
              <div className="max-h-56 overflow-y-auto space-y-1.5 font-mono text-[11px]">
                {events.map((ev) => (
                  <div
                    key={`${ev.sequence}-${ev.id}`}
                    className="flex items-start justify-between gap-2 border-b border-nyx-border/60 pb-1"
                  >
                    <div className="min-w-0">
                      <span className="text-nyx-accent">#{ev.sequence}</span>{' '}
                      <span className="font-semibold text-nyx-text">{ev.event_type}</span>
                      {ev.node_name ? (
                        <span className="text-nyx-muted"> · {ev.node_name}</span>
                      ) : null}
                    </div>
                    <span className="text-nyx-muted shrink-0">
                      {new Date(ev.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                ))}
                {!events.length &&
                  (session?.executions ?? []).map((ex) => (
                    <div
                      key={ex.id}
                      className="flex items-center justify-between border-b border-nyx-border/60 pb-1"
                    >
                      <span>
                        {ex.agent_name} ({ex.status})
                      </span>
                      <span className="text-nyx-muted">{ex.duration_ms}ms</span>
                    </div>
                  ))}
              </div>
            )}
          </Panel>

          {/* Claims Verification Status */}
          <Panel className="p-4 space-y-3">
            <h2 className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
              Claim Verification ({session?.claims.length ?? 0})
            </h2>
            {!session?.claims.length ? (
              <p className="text-xs text-nyx-muted">
                Extracted and cross-verified claims will appear here.
              </p>
            ) : (
              <div className="space-y-2.5">
                {session.claims.map((claim) => (
                  <div
                    key={claim.id}
                    className="border border-nyx-border p-3 rounded-[3px] bg-nyx-bg/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] font-semibold">
                        {claim.claim_code}
                      </span>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] text-nyx-muted">
                          conf {(claim.confidence * 100).toFixed(0)}%
                        </span>
                        <StatusTag status={claim.verification_status} />
                      </div>
                    </div>
                    <p className="mt-1.5 text-xs text-nyx-text leading-relaxed">
                      {claim.claim_text}
                    </p>
                    {claim.confidence_rationale ? (
                      <p className="mt-1 text-[11px] text-nyx-muted">
                        {claim.confidence_rationale}
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </Panel>

          {/* Detected Conflicts */}
          {detectedConflicts.length > 0 ? (
            <Panel className="p-4 border-nyx-amber/40 bg-nyx-amber-soft/30 space-y-2.5">
              <h2 className="font-mono text-[11px] uppercase tracking-wider text-nyx-amber flex items-center gap-1.5">
                <AlertTriangle className="h-3.5 w-3.5" />
                Detected Source Conflicts ({detectedConflicts.length})
              </h2>
              {detectedConflicts.map((cf, idx) => (
                <div key={`${cf.topic}-${idx}`} className="border border-nyx-amber/30 bg-white p-3 rounded-[3px] text-xs space-y-1.5">
                  <p className="font-semibold text-nyx-text">{cf.topic}</p>
                  <p className="text-nyx-text">
                    <span className="font-mono text-[11px] text-nyx-muted">Position A:</span>{' '}
                    {cf.statement_a}
                  </p>
                  <p className="text-nyx-text">
                    <span className="font-mono text-[11px] text-nyx-muted">Position B:</span>{' '}
                    {cf.statement_b}
                  </p>
                  <p className="text-[11px] text-nyx-muted">
                    Possible divergence: {cf.possible_reasons}
                  </p>
                </div>
              ))}
            </Panel>
          ) : null}
        </section>

        {/* RIGHT PANEL: Sources, Quality Factors & Evidence Snippets */}
        <aside className="lg:col-span-4 space-y-4">
          <Panel className="p-4">
            <h2 className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted mb-2.5">
              Discovered Sources ({session?.sources.length ?? 0})
            </h2>
            {!session?.sources.length ? (
              <p className="text-xs text-nyx-muted">
                Sources, quality assessments, and evidence passages appear once extraction runs.
              </p>
            ) : (
              <div className="max-h-72 overflow-y-auto divide-y divide-nyx-border border border-nyx-border rounded-[3px]">
                {session.sources.map((src) => (
                  <button
                    key={src.id}
                    type="button"
                    onClick={() => setSelectedSourceId(src.id)}
                    className={cn(
                      'w-full text-left px-3 py-2.5 transition-colors',
                      activeSource?.id === src.id ? 'bg-nyx-accent-soft/60' : 'hover:bg-nyx-subtle/50'
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] text-nyx-accent truncate">
                        {src.domain}
                      </span>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {src.is_duplicate ? (
                          <span className="font-mono text-[10px] text-nyx-amber">DUP</span>
                        ) : null}
                        <span className="font-mono text-[11px] text-nyx-muted">
                          Q {src.quality_score.toFixed(2)}
                        </span>
                      </div>
                    </div>
                    <p className="mt-0.5 text-xs font-medium text-nyx-text line-clamp-2">
                      {src.title}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </Panel>

          {activeSource ? (
            <Panel className="p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-[11px] uppercase text-nyx-accent">
                    {activeSource.source_type} · {activeSource.retrieval_status}
                  </span>
                  <h3 className="mt-0.5 text-sm font-semibold text-nyx-text">
                    {activeSource.title}
                  </h3>
                </div>
                <a
                  href={activeSource.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-nyx-muted hover:text-nyx-accent shrink-0"
                  title="Open original source"
                >
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>

              <div className="font-mono text-[11px] text-nyx-muted space-y-0.5">
                <p>Domain: {activeSource.domain}</p>
                {activeSource.author ? <p>Author: {activeSource.author}</p> : null}
                {activeSource.published_at ? (
                  <p>Published: {new Date(activeSource.published_at).toLocaleDateString()}</p>
                ) : null}
              </div>

              {Object.keys(activeSource.quality_factors || {}).length > 0 ? (
                <div className="pt-2 border-t border-nyx-border space-y-1.5">
                  <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                    Quality Assessment Factors
                  </p>
                  {Object.entries(activeSource.quality_factors).map(([factor, val]) => (
                    <div key={factor} className="space-y-0.5">
                      <div className="flex justify-between font-mono text-[11px]">
                        <span>{factor.replaceAll('_', ' ')}</span>
                        <span>{Number(val).toFixed(2)}</span>
                      </div>
                      <div className="h-1.5 w-full bg-nyx-subtle rounded-[1px] overflow-hidden">
                        <div
                          className="h-full bg-nyx-accent"
                          style={{ width: `${Math.min(100, Math.max(0, Number(val) * 100))}%` }}
                        />
                      </div>
                    </div>
                  ))}
                  {activeSource.quality_limitations ? (
                    <p className="mt-2 text-[11px] text-nyx-muted leading-relaxed">
                      <span className="font-semibold text-nyx-text">Limitations:</span>{' '}
                      {activeSource.quality_limitations}
                    </p>
                  ) : null}
                </div>
              ) : null}

              <div className="pt-2 border-t border-nyx-border space-y-2">
                <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                  Extracted Evidence Snippets
                </p>
                {activeSource.evidences.length ? (
                  activeSource.evidences.map((ev) => (
                    <blockquote
                      key={ev.id}
                      className="border-l-2 border-nyx-accent/50 pl-2.5 text-xs text-nyx-text leading-relaxed"
                    >
                      {ev.snippet}
                    </blockquote>
                  ))
                ) : (
                  <p className="text-xs text-nyx-muted leading-relaxed">
                    {activeSource.raw_excerpt}
                  </p>
                )}
              </div>
            </Panel>
          ) : null}
        </aside>
      </div>
    </AppShell>
  );
}
