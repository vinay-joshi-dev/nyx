'use client';

import React from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { ArrowUpRight, Bookmark, ExternalLink, Plus } from 'lucide-react';
import { AppShell } from '@/components/layout/AppShell';
import { Button, EmptyState, ErrorBanner, Panel, StatusTag } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type { DashboardData } from '@/types/nyx';

export default function DashboardPage() {
  const { user } = useAuth();
  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => apiFetch<DashboardData>('/api/dashboard'),
    enabled: Boolean(user),
    refetchInterval: 10_000,
  });

  return (
    <AppShell
      title={`Research Desk — ${user?.full_name ?? 'Analyst'}`}
      actions={
        <Link href="/research/new">
          <Button size="sm">
            <Plus className="h-3.5 w-3.5" />
            New research
          </Button>
        </Link>
      }
    >
      {error ? <ErrorBanner message={error.message} /> : null}

      {/* Compact Analytical Telemetry Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 border border-nyx-border bg-nyx-surface divide-y lg:divide-y-0 lg:divide-x divide-nyx-border rounded-[4px] mb-5">
        <div className="px-4 py-3">
          <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
            Completed Reports
          </p>
          <p className="mt-1 font-mono text-xl font-semibold">
            {isLoading ? '—' : data?.total_completed_reports ?? 0}
          </p>
        </div>
        <div className="px-4 py-3">
          <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
            Active Investigations
          </p>
          <p className="mt-1 font-mono text-xl font-semibold text-nyx-accent">
            {isLoading ? '—' : data?.research_in_progress ?? 0}
          </p>
        </div>
        <div className="px-4 py-3">
          <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
            Saved Briefs
          </p>
          <p className="mt-1 font-mono text-xl font-semibold">
            {isLoading ? '—' : data?.saved_reports_count ?? 0}
          </p>
        </div>
        <div className="px-4 py-3">
          <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
            Indexed Sources
          </p>
          <p className="mt-1 font-mono text-xl font-semibold">
            {isLoading ? '—' : data?.total_sources_collected ?? 0}
          </p>
        </div>
        <div className="px-4 py-3 col-span-2 lg:col-span-1">
          <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
            Cumulative Token Spend
          </p>
          <p className="mt-1 font-mono text-sm font-medium">
            {isLoading
              ? '—'
              : `${((data?.usage.tokens_input ?? 0) + (data?.usage.tokens_output ?? 0)).toLocaleString()} tok · $${(data?.usage.estimated_cost_usd ?? 0).toFixed(4)}`}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Primary Column: Recent Research Activity */}
        <div className="lg:col-span-8 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-mono uppercase tracking-wider text-nyx-muted">
              Recent Research Sessions
            </h2>
            <Link href="/research/new" className="text-xs text-nyx-accent hover:underline">
              Launch investigation →
            </Link>
          </div>

          {isLoading ? (
            <Panel className="p-6 text-xs font-mono text-nyx-muted">
              Loading research sessions...
            </Panel>
          ) : !data?.recent_sessions.length ? (
            <EmptyState
              title="No research investigations yet"
              description="Submit a research question to initiate autonomous planning, multi-query web discovery, cross-verification, and citation-audited synthesis."
              action={
                <Link href="/research/new">
                  <Button size="sm">Create first research brief</Button>
                </Link>
              }
            />
          ) : (
            <Panel className="divide-y divide-nyx-border overflow-hidden">
              {data.recent_sessions.map((session) => (
                <div
                  key={session.id}
                  className="px-4 py-3.5 hover:bg-nyx-subtle/50 transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <StatusTag status={session.status} />
                      <span className="font-mono text-[11px] uppercase text-nyx-muted">
                        {session.depth} · max {session.max_sources} src
                      </span>
                      {session.current_node ? (
                        <span className="font-mono text-[11px] text-nyx-muted">
                          @ {session.current_node}
                        </span>
                      ) : null}
                    </div>
                    <Link
                      href={`/research/${session.id}`}
                      className="mt-1.5 block text-sm font-medium text-nyx-text hover:text-nyx-accent truncate"
                    >
                      {session.title}
                    </Link>
                    <p className="mt-0.5 text-xs text-nyx-muted line-clamp-1">{session.question}</p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-[11px] text-nyx-muted">
                      {new Date(session.created_at).toLocaleDateString()}
                    </span>
                    <Link href={`/research/${session.id}`}>
                      <Button variant="secondary" size="sm">
                        Workspace
                      </Button>
                    </Link>
                    {session.report_id ? (
                      <Link href={`/reports/${session.report_id}`}>
                        <Button size="sm">
                          Report
                          <ArrowUpRight className="h-3 w-3" />
                        </Button>
                      </Link>
                    ) : null}
                  </div>
                </div>
              ))}
            </Panel>
          )}
        </div>

        {/* Secondary Column: Saved Reports & Recent Sources */}
        <div className="lg:col-span-4 space-y-5">
          <section className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-mono uppercase tracking-wider text-nyx-muted flex items-center gap-1.5">
                <Bookmark className="h-3 w-3" />
                Saved Reports
              </h2>
            </div>

            {!data?.saved_reports.length ? (
              <Panel className="p-4 text-xs text-nyx-muted">
                Bookmark completed reports to pin key intelligence briefs here.
              </Panel>
            ) : (
              <Panel className="divide-y divide-nyx-border">
                {data.saved_reports.map((rep) => (
                  <Link
                    key={rep.id}
                    href={`/reports/${rep.id}`}
                    className="block px-3.5 py-2.5 hover:bg-nyx-subtle/50 transition-colors"
                  >
                    <p className="text-xs font-medium text-nyx-text line-clamp-1">{rep.title}</p>
                    <p className="mt-0.5 text-[11px] text-nyx-muted line-clamp-2">
                      {rep.executive_summary}
                    </p>
                  </Link>
                ))}
              </Panel>
            )}
          </section>

          <section className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-mono uppercase tracking-wider text-nyx-muted">
                Recent Collected Sources
              </h2>
              <Link href="/sources" className="text-xs text-nyx-accent hover:underline">
                Explore all →
              </Link>
            </div>

            {!data?.recent_sources.length ? (
              <Panel className="p-4 text-xs text-nyx-muted">
                Extracted and quality-scored web sources appear here as research runs.
              </Panel>
            ) : (
              <Panel className="divide-y divide-nyx-border">
                {data.recent_sources.map((src) => (
                  <div key={src.id} className="px-3.5 py-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] text-nyx-accent truncate">
                        {src.domain}
                      </span>
                      <span className="font-mono text-[11px] text-nyx-muted">
                        Q {src.quality_score.toFixed(2)}
                      </span>
                    </div>
                    <a
                      href={src.url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-0.5 flex items-center gap-1 text-xs font-medium text-nyx-text hover:text-nyx-accent line-clamp-1"
                    >
                      <span className="truncate">{src.title}</span>
                      <ExternalLink className="h-3 w-3 shrink-0" />
                    </a>
                  </div>
                ))}
              </Panel>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  );
}
