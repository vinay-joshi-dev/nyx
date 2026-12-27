'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowRight, SlidersHorizontal } from 'lucide-react';
import { AppShell } from '@/components/layout/AppShell';
import {
  Button,
  ErrorBanner,
  FieldLabel,
  Panel,
  TextInput,
  cn,
} from '@/components/ui/primitives';
import { ApiError, apiFetch } from '@/lib/api';
import type { ReportLanguage, ResearchDepth, ResearchSession } from '@/types/nyx';

const STARTER_QUESTIONS = [
  'Compare the AI development ecosystems of India, USA and China.',
  'What are the major developments in humanoid robotics?',
  'Analyze the electric vehicle market in India.',
  'Compare the technical capabilities of different open-source LLMs.',
];

const DEPTH_OPTIONS: Array<{ value: ResearchDepth; label: string; detail: string; sources: number }> = [
  {
    value: 'quick',
    label: 'Quick',
    detail: '3 targeted queries · rapid synthesis',
    sources: 6,
  },
  {
    value: 'standard',
    label: 'Standard',
    detail: '5 queries · cross-verification & conflicts',
    sources: 12,
  },
  {
    value: 'deep',
    label: 'Deep',
    detail: '8 queries · exhaustive verification loop',
    sources: 20,
  },
];

const formSchema = z.object({
  question: z.string().min(10, 'Provide a research question of at least 10 characters'),
  title: z.string().max(240).optional(),
  depth: z.enum(['quick', 'standard', 'deep']),
  report_language: z.enum(['en', 'hi']),
  max_sources: z.coerce.number().min(3).max(50),
  date_range_start: z.string().optional(),
  date_range_end: z.string().optional(),
  preferred_domains: z.string().optional(),
  excluded_domains: z.string().optional(),
  instructions: z.string().max(4000).optional(),
  require_plan_approval: z.boolean(),
});

type FormValues = z.infer<typeof formSchema>;

export default function NewResearchPage() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      question: '',
      title: '',
      depth: 'standard',
      report_language: 'en',
      max_sources: 12,
      require_plan_approval: false,
    },
  });

  const selectedDepth = watch('depth');
  const selectedLanguage = watch('report_language');

  const onSubmit = async (values: FormValues) => {
    setServerError(null);
    const parseDomains = (raw?: string) =>
      (raw ?? '')
        .split(',')
        .map((d) => d.trim())
        .filter(Boolean);

    try {
      const created = await apiFetch<ResearchSession>('/api/research', {
        method: 'POST',
        body: JSON.stringify({
          question: values.question,
          title: values.title?.trim() || null,
          depth: values.depth,
          report_language: values.report_language,
          max_sources: values.max_sources,
          date_range_start: values.date_range_start
            ? new Date(values.date_range_start).toISOString()
            : null,
          date_range_end: values.date_range_end
            ? new Date(values.date_range_end).toISOString()
            : null,
          source_preferences: {
            preferred_domains: parseDomains(values.preferred_domains),
            excluded_domains: parseDomains(values.excluded_domains),
            source_types: [],
          },
          instructions: values.instructions?.trim() || null,
          require_plan_approval: values.require_plan_approval,
          auto_start: true,
        }),
      });
      router.push(`/research/${created.id}`);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Failed to create research session');
    }
  };

  return (
    <AppShell title="New Research Investigation">
      <div className="max-w-4xl mx-auto">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
          {serverError ? <ErrorBanner message={serverError} /> : null}

          <Panel className="p-6 space-y-4">
            <div>
              <FieldLabel htmlFor="question">Research Objective / Question</FieldLabel>
              <textarea
                id="question"
                rows={4}
                placeholder="State the analytical question, scope, geography, or comparative axes you want Nyx to investigate..."
                {...register('question')}
                className="w-full border border-nyx-border bg-nyx-surface p-3.5 font-serif text-lg leading-relaxed text-nyx-text placeholder:text-nyx-muted/60 rounded-[3px] focus:border-nyx-accent focus:outline-none"
              />
              {errors.question ? (
                <p className="mt-1 text-xs text-nyx-red">{errors.question.message}</p>
              ) : null}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-mono text-[11px] text-nyx-muted mr-1">Examples:</span>
              {STARTER_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => setValue('question', q, { shouldValidate: true })}
                  className="border border-nyx-border bg-nyx-subtle/70 hover:bg-nyx-subtle px-2 py-1 text-[11px] text-nyx-text rounded-[2px] text-left"
                >
                  {q}
                </button>
              ))}
            </div>

            <div className="pt-2 border-t border-nyx-border">
              <FieldLabel>Research Depth</FieldLabel>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {DEPTH_OPTIONS.map((opt) => {
                  const active = selectedDepth === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => {
                        setValue('depth', opt.value);
                        setValue('max_sources', opt.sources);
                      }}
                      className={cn(
                        'text-left border p-3 rounded-[3px] transition-colors',
                        active
                          ? 'border-nyx-accent bg-nyx-accent-soft/60'
                          : 'border-nyx-border bg-nyx-surface hover:bg-nyx-subtle/50'
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-medium text-nyx-text">{opt.label}</span>
                        <span className="font-mono text-[11px] text-nyx-muted">
                          ~{opt.sources} src
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-nyx-muted">{opt.detail}</p>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="pt-2 border-t border-nyx-border">
              <FieldLabel>Report Language</FieldLabel>
              <div className="grid grid-cols-2 gap-3">
                {(
                  [
                    { value: 'en', label: 'English', sub: 'Executive institutional report in English' },
                    { value: 'hi', label: 'हिन्दी (Hindi)', sub: 'Devanagari report with verified citations' },
                  ] as Array<{ value: ReportLanguage; label: string; sub: string }>
                ).map((langOpt) => (
                  <button
                    key={langOpt.value}
                    type="button"
                    onClick={() => setValue('report_language', langOpt.value)}
                    className={cn(
                      'text-left border p-3 rounded-[3px] transition-colors',
                      selectedLanguage === langOpt.value
                        ? 'border-nyx-accent bg-nyx-accent-soft/60'
                        : 'border-nyx-border bg-nyx-surface hover:bg-nyx-subtle/50'
                    )}
                  >
                    <p className="text-sm font-medium text-nyx-text">{langOpt.label}</p>
                    <p className="mt-0.5 text-xs text-nyx-muted">{langOpt.sub}</p>
                  </button>
                ))}
              </div>
            </div>

            <div className="pt-2">
              <button
                type="button"
                onClick={() => setShowAdvanced((v) => !v)}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-nyx-muted hover:text-nyx-text"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                {showAdvanced ? 'Hide source & workflow constraints' : 'Configure source preferences, date range, and checkpoints'}
              </button>
            </div>

            {showAdvanced ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-nyx-border">
                <div>
                  <FieldLabel htmlFor="title">Custom Brief Title (optional)</FieldLabel>
                  <TextInput id="title" placeholder="Auto-generated if omitted" {...register('title')} />
                </div>
                <div>
                  <FieldLabel htmlFor="max_sources">Maximum Sources (3–50)</FieldLabel>
                  <TextInput
                    id="max_sources"
                    type="number"
                    min={3}
                    max={50}
                    {...register('max_sources')}
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="date_range_start">Published After</FieldLabel>
                  <TextInput id="date_range_start" type="date" {...register('date_range_start')} />
                </div>
                <div>
                  <FieldLabel htmlFor="date_range_end">Published Before</FieldLabel>
                  <TextInput id="date_range_end" type="date" {...register('date_range_end')} />
                </div>
                <div>
                  <FieldLabel htmlFor="preferred_domains">Preferred Domains (comma-separated)</FieldLabel>
                  <TextInput
                    id="preferred_domains"
                    placeholder="arxiv.org, reuters.com, iea.org"
                    {...register('preferred_domains')}
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="excluded_domains">Excluded Domains (comma-separated)</FieldLabel>
                  <TextInput
                    id="excluded_domains"
                    placeholder="pinterest.com, quora.com"
                    {...register('excluded_domains')}
                  />
                </div>
                <div className="sm:col-span-2">
                  <FieldLabel htmlFor="instructions">Additional Analyst Instructions</FieldLabel>
                  <textarea
                    id="instructions"
                    rows={2}
                    placeholder="e.g., Prioritize primary regulatory filings and distinguish 2025 vs 2026 forecasts."
                    {...register('instructions')}
                    className="w-full border border-nyx-border bg-nyx-surface p-2.5 text-sm text-nyx-text rounded-[3px] focus:border-nyx-accent focus:outline-none"
                  />
                </div>
                <div className="sm:col-span-2 flex items-center gap-2">
                  <input
                    id="require_plan_approval"
                    type="checkbox"
                    {...register('require_plan_approval')}
                    className="h-4 w-4 accent-nyx-accent"
                  />
                  <label htmlFor="require_plan_approval" className="text-xs text-nyx-text">
                    Pause after Research Planner for human plan approval before running web searches
                  </label>
                </div>
              </div>
            ) : null}
          </Panel>

          <div className="flex items-center justify-between">
            <p className="font-mono text-[11px] text-nyx-muted">
              Runs asynchronously on Nyx LangGraph worker · Live progress streams via SSE
            </p>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Dispatching...' : 'Start autonomous research'}
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}
