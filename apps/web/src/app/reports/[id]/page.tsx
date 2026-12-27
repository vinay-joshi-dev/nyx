'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import { useParams, useSearchParams } from 'next/navigation';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  Bookmark,
  Check,
  Copy,
  Download,
  ExternalLink,
  Languages,
  Share2,
  ShieldCheck,
  X,
} from 'lucide-react';
import { CitedProse, ExtractedDataChart } from '@/components/reports/ReportContent';
import { Button, ErrorBanner, Panel, StatusTag, cn } from '@/components/ui/primitives';
import { apiFetch, downloadReportExport } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type { ReportLanguage, ResearchReportDetail, ResearchSource } from '@/types/nyx';

export default function ResearchReportPage() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const shareToken = searchParams.get('share_token');
  const reportId = params.id;
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [selectedSource, setSelectedSource] = useState<ResearchSource | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [shareCopied, setShareCopied] = useState(false);
  const [selectedLang, setSelectedLang] = useState<ReportLanguage | null>(null);

  const queryParams = new URLSearchParams();
  if (shareToken) queryParams.set('share_token', shareToken);
  if (selectedLang) queryParams.set('lang', selectedLang);
  const queryString = queryParams.toString();
  const queryPath = `/api/reports/${reportId}${queryString ? `?${queryString}` : ''}`;

  const { data: report, isLoading, error } = useQuery({
    queryKey: ['report', reportId, shareToken, selectedLang],
    queryFn: () =>
      apiFetch<ResearchReportDetail>(queryPath, {
        skipAuth: Boolean(shareToken && !user),
      }),
    enabled: Boolean(user || shareToken),
  });

  const translateMutation = useMutation({
    mutationFn: (targetLanguage: ReportLanguage) =>
      apiFetch<ResearchReportDetail>(`/api/reports/${reportId}/translate`, {
        method: 'POST',
        body: JSON.stringify({ target_language: targetLanguage }),
      }),
    onSuccess: (updated) => {
      setSelectedLang(updated.active_language);
      queryClient.setQueryData(['report', reportId, shareToken, updated.active_language], updated);
    },
  });

  const activeLang: ReportLanguage = report?.active_language ?? selectedLang ?? 'en';

  const handleLanguageSwitch = (target: ReportLanguage) => {
    if (!report || target === activeLang) return;
    if (report.available_languages.includes(target)) {
      setSelectedLang(target);
      return;
    }
    if (user) {
      translateMutation.mutate(target);
    }
  };

  const saveMutation = useMutation({
    mutationFn: async (currentlySaved: boolean) => {
      return apiFetch<{ saved: boolean }>(`/api/reports/${reportId}/save`, {
        method: currentlySaved ? 'DELETE' : 'POST',
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['report', reportId, shareToken] });
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });

  const shareMutation = useMutation({
    mutationFn: async (enable: boolean) => {
      return apiFetch<{ is_shared: boolean; share_token: string | null }>(
        `/api/reports/${reportId}/share`,
        {
          method: 'POST',
          body: JSON.stringify({ is_shared: enable }),
        }
      );
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['report', reportId, shareToken] });
    },
  });

  const sourceIndexMap = useMemo(() => {
    const map = new Map<string, { num: number; source: ResearchSource }>();
    const sources = report?.sources ?? [];
    sources.forEach((src, idx) => {
      map.set(src.id, { num: idx + 1, source: src });
      // Also map synthetic src_ hashes if present in citation metadata
      const orderedCitations = (report?.sections ?? []).flatMap((sec) => sec.citations ?? []);
      orderedCitations.forEach((c) => {
        if (c.source_id && !map.has(c.source_id) && sources[idx]) {
          // Only fallback map if exact UUID missing
        }
      });
    });
    // Build deterministic mapping from section citation IDs to sources when non-UUID tags are used
    const allCitedIds = Array.from(
      new Set(
        (report?.sections ?? [])
          .flatMap((s) => s.citations ?? [])
          .map((c) => c.source_id)
          .filter(Boolean)
      )
    );
    allCitedIds.forEach((cid, i) => {
      const target = sources[i];
      if (!map.has(cid) && target) {
        map.set(cid, { num: i + 1, source: target });
      }
    });
    return map;
  }, [report]);

  const copyCitation = async (source: ResearchSource) => {
    const formatted = `${source.title}. ${source.domain}. ${source.url}`;
    await navigator.clipboard.writeText(formatted);
    setCopiedId(source.id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  const copyShareUrl = async () => {
    if (!report?.share_token) return;
    const url = `${window.location.origin}/reports/${report.id}?share_token=${report.share_token}`;
    await navigator.clipboard.writeText(url);
    setShareCopied(true);
    setTimeout(() => setShareCopied(false), 1800);
  };

  return (
    <div className="min-h-screen bg-nyx-bg text-nyx-text">
      <header className="sticky top-0 z-30 border-b border-nyx-border bg-nyx-surface/95 backdrop-blur-sm">
        <div className="max-w-[1440px] mx-auto h-12 px-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link href={user ? '/dashboard' : '/'} className="font-semibold text-sm flex items-center gap-2">
              <span className="inline-flex h-5 w-5 items-center justify-center bg-nyx-text text-white font-mono text-[11px] rounded-[2px]">
                N
              </span>
              <span>Nyx Report</span>
            </Link>
            {report ? (
              <span className="hidden sm:inline font-mono text-[11px] text-nyx-muted border-l border-nyx-border pl-3">
                {new Date(report.created_at).toLocaleDateString()}
              </span>
            ) : null}
          </div>

          {report ? (
            <div className="flex items-center gap-2 flex-wrap">
              <div className="inline-flex items-center border border-nyx-border rounded-[3px] overflow-hidden bg-nyx-subtle/50">
                <Languages className="h-3.5 w-3.5 text-nyx-muted ml-2 mr-1" />
                {(['en', 'hi'] as const).map((code) => (
                  <button
                    key={code}
                    type="button"
                    disabled={translateMutation.isPending}
                    onClick={() => handleLanguageSwitch(code)}
                    className={cn(
                      'px-2 py-1 text-xs font-medium transition-colors',
                      activeLang === code
                        ? 'bg-nyx-accent text-white'
                        : 'text-nyx-muted hover:text-nyx-text'
                    )}
                  >
                    {code === 'en' ? 'English' : 'हिन्दी'}
                  </button>
                ))}
              </div>
              {translateMutation.isPending ? (
                <span className="font-mono text-[11px] text-nyx-accent">Translating...</span>
              ) : null}
              {user ? (
                <>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => saveMutation.mutate(report.is_saved)}
                  >
                    <Bookmark className="h-3.5 w-3.5" />
                    {report.is_saved ? 'Saved' : 'Save'}
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => shareMutation.mutate(!report.is_shared)}
                  >
                    <Share2 className="h-3.5 w-3.5" />
                    {report.is_shared ? 'Disable share' : 'Share'}
                  </Button>
                  {report.is_shared && report.share_token ? (
                    <Button variant="ghost" size="sm" onClick={() => void copyShareUrl()}>
                      {shareCopied ? <Check className="h-3.5 w-3.5 text-nyx-accent" /> : <Copy className="h-3.5 w-3.5" />}
                      {shareCopied ? 'Link copied' : 'Copy link'}
                    </Button>
                  ) : null}
                </>
              ) : null}
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  void downloadReportExport(
                    report.id,
                    'markdown',
                    `nyx-report-${report.id.slice(0, 8)}-${activeLang}.md`,
                    shareToken,
                    activeLang
                  )
                }
              >
                <Download className="h-3.5 w-3.5" />
                Markdown
              </Button>
              <Button
                size="sm"
                onClick={() =>
                  void downloadReportExport(
                    report.id,
                    'pdf',
                    `nyx-report-${report.id.slice(0, 8)}-${activeLang}.pdf`,
                    shareToken,
                    activeLang
                  )
                }
              >
                <Download className="h-3.5 w-3.5" />
                PDF
              </Button>
            </div>
          ) : null}
        </div>
      </header>

      <main className="max-w-[1440px] mx-auto px-4 py-6">
        {error ? <ErrorBanner message={error.message} /> : null}
        {translateMutation.error ? (
          <div className="mb-4">
            <ErrorBanner message={translateMutation.error.message} />
          </div>
        ) : null}
        {isLoading ? (
          <Panel className="p-8 font-mono text-xs text-nyx-muted">
            Loading research report & provenance...
          </Panel>
        ) : null}

        {report ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Table of Contents */}
            <aside className="hidden lg:block lg:col-span-2 sticky top-16 space-y-2">
              <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                Contents
              </p>
              <nav className="space-y-1 text-xs">
                <a href="#executive-summary" className="block py-1 text-nyx-muted hover:text-nyx-text">
                  Executive Summary
                </a>
                <a href="#methodology" className="block py-1 text-nyx-muted hover:text-nyx-text">
                  Methodology
                </a>
                {report.sections.map((sec) => (
                  <a
                    key={sec.id}
                    href={`#${sec.section_key}`}
                    className="block py-1 text-nyx-muted hover:text-nyx-text truncate"
                  >
                    {sec.title}
                  </a>
                ))}
                <a href="#limitations" className="block py-1 text-nyx-muted hover:text-nyx-text">
                  Limitations
                </a>
                <a href="#conclusions" className="block py-1 text-nyx-muted hover:text-nyx-text">
                  Conclusions
                </a>
              </nav>
            </aside>

            {/* Main Editorial Report */}
            <article className={selectedSource ? 'lg:col-span-6 space-y-6' : 'lg:col-span-7 space-y-6'}>
              <Panel className="p-7 sm:p-9 space-y-7">
                <header className="border-b border-nyx-border pb-6">
                  <div className="flex items-center justify-between gap-2 flex-wrap mb-3">
                    <span className="font-mono text-[11px] uppercase tracking-wider text-nyx-accent flex items-center gap-1.5">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      {report.citation_validation_summary?.passed
                        ? `Citation Audit Passed (${report.citation_validation_summary.total_citations_checked ?? 0} checked)`
                        : 'Citation Audit Flagged Items — Review Limitations'}
                    </span>
                    <span className="font-mono text-[11px] text-nyx-muted">
                      {report.sources.length} Sources · {report.claims.length} Claims
                    </span>
                  </div>
                  <h1 className="font-serif text-3xl font-medium tracking-tight leading-tight text-nyx-text">
                    {report.title}
                  </h1>
                </header>

                <section id="executive-summary" className="space-y-2">
                  <h2 className="font-serif text-xl font-medium">Executive Summary</h2>
                  <CitedProse
                    text={report.executive_summary}
                    sourceIndexMap={sourceIndexMap}
                    onSelectCitation={setSelectedSource}
                  />
                </section>

                <section id="methodology" className="space-y-2 pt-4 border-t border-nyx-border">
                  <h2 className="font-serif text-xl font-medium">Research Methodology</h2>
                  <p className="text-sm leading-[1.7] text-nyx-muted whitespace-pre-line">
                    {report.methodology}
                  </p>
                </section>

                {report.charts_data?.length > 0 ? (
                  <section className="space-y-3 pt-4 border-t border-nyx-border">
                    <h2 className="font-serif text-xl font-medium">Extracted Quantitative Data</h2>
                    <div className="grid grid-cols-1 gap-4">
                      {report.charts_data.map((chart) => (
                        <ExtractedDataChart key={chart.chart_id} chart={chart} />
                      ))}
                    </div>
                  </section>
                ) : null}

                {report.sections.map((sec) => (
                  <section
                    key={sec.id}
                    id={sec.section_key}
                    className="space-y-2 pt-4 border-t border-nyx-border"
                  >
                    <h2 className="font-serif text-xl font-medium">{sec.title}</h2>
                    <CitedProse
                      text={sec.content_markdown}
                      sourceIndexMap={sourceIndexMap}
                      onSelectCitation={setSelectedSource}
                    />
                  </section>
                ))}

                <section id="limitations" className="space-y-2 pt-4 border-t border-nyx-border">
                  <h2 className="font-serif text-xl font-medium flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-nyx-amber" />
                    Limitations & Uncertainty
                  </h2>
                  <p className="text-sm leading-[1.7] text-nyx-muted whitespace-pre-line">
                    {report.limitations}
                  </p>
                </section>

                <section id="conclusions" className="space-y-2 pt-4 border-t border-nyx-border">
                  <h2 className="font-serif text-xl font-medium">Conclusions</h2>
                  <CitedProse
                    text={report.conclusions}
                    sourceIndexMap={sourceIndexMap}
                    onSelectCitation={setSelectedSource}
                  />
                </section>
              </Panel>
            </article>

            {/* Right Column: Interactive Citation & Evidence Inspector */}
            <aside className={selectedSource ? 'lg:col-span-4 sticky top-16 space-y-4' : 'lg:col-span-3 sticky top-16 space-y-4'}>
              {selectedSource ? (
                <Panel className="p-4 space-y-3 border-nyx-accent/50">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="font-mono text-[11px] uppercase text-nyx-accent">
                        Citation Evidence
                      </span>
                      <h3 className="text-sm font-semibold mt-0.5">{selectedSource.title}</h3>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedSource(null)}
                      className="text-nyx-muted hover:text-nyx-text"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="font-mono text-[11px] text-nyx-muted space-y-0.5">
                    <p>Domain: {selectedSource.domain}</p>
                    <p>Type: {selectedSource.source_type}</p>
                    <p>Quality Score: {selectedSource.quality_score.toFixed(2)}</p>
                  </div>

                  {selectedSource.quality_limitations ? (
                    <p className="text-[11px] text-nyx-muted bg-nyx-subtle p-2 rounded-[2px]">
                      {selectedSource.quality_limitations}
                    </p>
                  ) : null}

                  <div className="space-y-2 pt-2 border-t border-nyx-border">
                    <p className="font-mono text-[11px] uppercase text-nyx-muted">
                      Supporting Evidence Snippets
                    </p>
                    {selectedSource.evidences.length ? (
                      selectedSource.evidences.map((ev) => (
                        <blockquote
                          key={ev.id}
                          className="border-l-2 border-nyx-accent pl-2.5 text-xs leading-relaxed"
                        >
                          {ev.snippet}
                        </blockquote>
                      ))
                    ) : (
                      <p className="text-xs leading-relaxed">{selectedSource.raw_excerpt}</p>
                    )}
                  </div>

                  <div className="pt-2 border-t border-nyx-border flex items-center gap-2">
                    <a
                      href={selectedSource.url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex-1"
                    >
                      <Button variant="secondary" size="sm" className="w-full">
                        <ExternalLink className="h-3.5 w-3.5" />
                        Visit source
                      </Button>
                    </a>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void copyCitation(selectedSource)}
                    >
                      {copiedId === selectedSource.id ? (
                        <Check className="h-3.5 w-3.5 text-nyx-accent" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                      {copiedId === selectedSource.id ? 'Copied' : 'Copy citation'}
                    </Button>
                  </div>
                </Panel>
              ) : (
                <Panel className="p-4">
                  <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                    Evidence Inspector
                  </p>
                  <p className="mt-1.5 text-xs text-nyx-muted leading-relaxed">
                    Click any inline citation badge <span className="font-mono">[1]</span> or source
                    below to inspect its extracted snippets, quality criteria, and limitations.
                  </p>
                </Panel>
              )}

              <Panel className="p-4 space-y-2.5">
                <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                  Referenced Sources ({report.sources.length})
                </p>
                <div className="max-h-72 overflow-y-auto divide-y divide-nyx-border">
                  {report.sources.map((src, i) => (
                    <button
                      key={src.id}
                      type="button"
                      onClick={() => setSelectedSource(src)}
                      className="w-full text-left py-2 hover:bg-nyx-subtle/50 px-1.5 rounded-[2px]"
                    >
                      <div className="flex items-center justify-between font-mono text-[11px]">
                        <span className="text-nyx-accent">[{i + 1}] {src.domain}</span>
                        <span className="text-nyx-muted">Q {src.quality_score.toFixed(2)}</span>
                      </div>
                      <p className="text-xs font-medium line-clamp-1 mt-0.5">{src.title}</p>
                    </button>
                  ))}
                </div>
              </Panel>

              <Panel className="p-4 space-y-2">
                <p className="font-mono text-[11px] uppercase tracking-wider text-nyx-muted">
                  Verified Claims ({report.claims.length})
                </p>
                <div className="max-h-56 overflow-y-auto space-y-2">
                  {report.claims.map((clm) => (
                    <div key={clm.id} className="border border-nyx-border p-2 rounded-[2px] text-xs">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-mono text-[10px]">{clm.claim_code}</span>
                        <StatusTag status={clm.verification_status} />
                      </div>
                      <p className="text-[11px] leading-relaxed">{clm.claim_text}</p>
                    </div>
                  ))}
                </div>
              </Panel>
            </aside>
          </div>
        ) : null}
      </main>
    </div>
  );
}
