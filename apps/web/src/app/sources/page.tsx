'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { ExternalLink, Search } from 'lucide-react';
import { AppShell } from '@/components/layout/AppShell';
import { EmptyState, ErrorBanner, Panel, TextInput, cn } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type { ResearchSource, SourceDetail } from '@/types/nyx';

export default function SourcesExplorerPage() {
  const { user } = useAuth();
  const [search, setSearch] = useState('');
  const [domain, setDomain] = useState('');
  const [sourceType, setSourceType] = useState('');
  const [minQuality, setMinQuality] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const queryParams = new URLSearchParams();
  if (search.trim()) queryParams.set('q', search.trim());
  if (domain.trim()) queryParams.set('domain', domain.trim());
  if (sourceType) queryParams.set('source_type', sourceType);
  if (minQuality) queryParams.set('min_quality', minQuality);

  const { data, isLoading, error } = useQuery({
    queryKey: ['sources', search, domain, sourceType, minQuality],
    queryFn: () =>
      apiFetch<{ items: ResearchSource[]; total: number }>(
        `/api/sources?${queryParams.toString()}`
      ),
    enabled: Boolean(user),
  });

  const { data: detail } = useQuery({
    queryKey: ['source-detail', selectedId],
    queryFn: () => apiFetch<SourceDetail>(`/api/sources/${selectedId}`),
    enabled: Boolean(user && selectedId),
  });

  return (
    <AppShell title="Sources Explorer">
      {error ? <ErrorBanner message={error.message} /> : null}

      <Panel className="p-3.5 mb-5 grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-nyx-muted absolute left-3 top-2.5" />
          <TextInput
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search titles or excerpts..."
            className="pl-8"
          />
        </div>
        <TextInput
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
          placeholder="Filter domain (e.g. iea.org)"
        />
        <select
          value={sourceType}
          onChange={(e) => setSourceType(e.target.value)}
          className="h-9 border border-nyx-border bg-nyx-surface px-3 text-sm rounded-[3px] focus:border-nyx-accent focus:outline-none"
        >
          <option value="">All source types</option>
          <option value="official">Official</option>
          <option value="academic">Academic</option>
          <option value="primary">Primary</option>
          <option value="news">News</option>
          <option value="secondary">Secondary</option>
        </select>
        <select
          value={minQuality}
          onChange={(e) => setMinQuality(e.target.value)}
          className="h-9 border border-nyx-border bg-nyx-surface px-3 text-sm rounded-[3px] focus:border-nyx-accent focus:outline-none"
        >
          <option value="">Any quality score</option>
          <option value="0.5">Quality &ge; 0.50</option>
          <option value="0.7">Quality &ge; 0.70</option>
          <option value="0.85">Quality &ge; 0.85</option>
        </select>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-7">
          {isLoading ? (
            <Panel className="p-6 font-mono text-xs text-nyx-muted">
              Querying indexed sources...
            </Panel>
          ) : !data?.items.length ? (
            <EmptyState
              title="No matching sources found"
              description="Sources extracted during your research sessions will appear here with quality criteria and evidence links."
            />
          ) : (
            <Panel className="divide-y divide-nyx-border">
              {data.items.map((src) => (
                <button
                  key={src.id}
                  type="button"
                  onClick={() => setSelectedId(src.id)}
                  className={cn(
                    'w-full text-left px-4 py-3 transition-colors',
                    selectedId === src.id ? 'bg-nyx-accent-soft/60' : 'hover:bg-nyx-subtle/50'
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-nyx-accent">
                      {src.domain} · {src.source_type}
                    </span>
                    <span className="font-mono text-[11px] text-nyx-muted">
                      Q {src.quality_score.toFixed(2)}
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-medium text-nyx-text">{src.title}</p>
                  <p className="mt-1 text-xs text-nyx-muted line-clamp-2">{src.raw_excerpt}</p>
                </button>
              ))}
            </Panel>
          )}
        </div>

        <div className="lg:col-span-5">
          {detail ? (
            <Panel className="p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-[11px] uppercase text-nyx-accent">
                    {detail.domain} · {detail.source_type}
                  </span>
                  <h2 className="mt-1 font-serif text-lg font-medium">{detail.title}</h2>
                </div>
                <a href={detail.url} target="_blank" rel="noreferrer" className="text-nyx-muted hover:text-nyx-accent">
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>

              {detail.quality_limitations ? (
                <p className="text-xs text-nyx-muted bg-nyx-subtle p-2.5 rounded-[2px]">
                  <span className="font-semibold text-nyx-text">Limitations:</span>{' '}
                  {detail.quality_limitations}
                </p>
              ) : null}

              <div className="space-y-2">
                <p className="font-mono text-[11px] uppercase text-nyx-muted">
                  Evidence Snippets ({detail.evidences.length})
                </p>
                {detail.evidences.map((ev) => (
                  <blockquote
                    key={ev.id}
                    className="border-l-2 border-nyx-accent/50 pl-2.5 text-xs leading-relaxed"
                  >
                    {ev.snippet}
                  </blockquote>
                ))}
              </div>

              {detail.associated_reports.length > 0 ? (
                <div className="pt-3 border-t border-nyx-border space-y-1.5">
                  <p className="font-mono text-[11px] uppercase text-nyx-muted">
                    Associated Research Reports
                  </p>
                  {detail.associated_reports.map((rep) => (
                    <Link
                      key={rep.id}
                      href={`/reports/${rep.id}`}
                      className="block text-xs text-nyx-accent hover:underline"
                    >
                      {rep.title} →
                    </Link>
                  ))}
                </div>
              ) : null}
            </Panel>
          ) : (
            <Panel className="p-6 text-xs text-nyx-muted">
              Select any source from the table to inspect quality factors, extracted evidence
              snippets, and associated research reports.
            </Panel>
          )}
        </div>
      </div>
    </AppShell>
  );
}
