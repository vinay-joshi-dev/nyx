'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, CheckCircle2, FileSearch, GitCompare, ShieldCheck } from 'lucide-react';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/primitives';

export default function HomePage() {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && user) {
      router.replace('/dashboard');
    }
  }, [isLoading, user, router]);

  return (
    <div className="min-h-screen bg-nyx-bg text-nyx-text flex flex-col">
      <header className="border-b border-nyx-border bg-nyx-surface">
        <div className="max-w-6xl mx-auto h-14 px-6 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-6 w-6 items-center justify-center bg-nyx-text text-white font-mono text-xs rounded-[2px]">
              N
            </span>
            <span className="font-semibold tracking-tight">Nyx</span>
            <span className="font-mono text-[11px] text-nyx-muted border-l border-nyx-border pl-2.5">
              AUTONOMOUS RESEARCH INTELLIGENCE
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/login">
              <Button variant="ghost" size="sm">
                Sign in
              </Button>
            </Link>
            <Link href="/register">
              <Button size="sm">Create workspace</Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl mx-auto w-full px-6 py-16">
        <div className="max-w-3xl">
          <p className="font-mono text-xs uppercase tracking-widest text-nyx-accent mb-3">
            Evidence-Backed Research Orchestration
          </p>
          <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight leading-[1.12] text-nyx-text">
            Autonomous multi-agent research with verifiable provenance.
          </h1>
          <p className="mt-5 text-base text-nyx-muted leading-relaxed max-w-2xl">
            Nyx plans multi-query investigations, audits source credibility, deduplicates syndicated
            claims, cross-verifies findings, surfaces contradictions without silent smoothing, and
            validates every citation against extracted evidence.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link href="/register">
              <Button>
                Open Research Desk
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link href="/login">
              <Button variant="secondary">Sign in to existing desk</Button>
            </Link>
          </div>
        </div>

        <div className="mt-14 grid grid-cols-1 md:grid-cols-4 border border-nyx-border bg-nyx-surface divide-y md:divide-y-0 md:divide-x divide-nyx-border rounded-[4px]">
          <div className="p-5">
            <FileSearch className="h-4 w-4 text-nyx-accent mb-3" />
            <h2 className="text-sm font-semibold">12-Node LangGraph</h2>
            <p className="mt-1.5 text-xs text-nyx-muted leading-relaxed">
              Stateful planning, query fan-out, SSRF-safe extraction, and persistent PostgreSQL
              checkpoints.
            </p>
          </div>
          <div className="p-5">
            <ShieldCheck className="h-4 w-4 text-nyx-accent mb-3" />
            <h2 className="text-sm font-semibold">Transparent Credibility</h2>
            <p className="mt-1.5 text-xs text-nyx-muted leading-relaxed">
              Explicit authority, recency, primary-source, and limitation breakdowns per source.
            </p>
          </div>
          <div className="p-5">
            <GitCompare className="h-4 w-4 text-nyx-accent mb-3" />
            <h2 className="text-sm font-semibold">Conflict Preservation</h2>
            <p className="mt-1.5 text-xs text-nyx-muted leading-relaxed">
              Disagreements across sources are surfaced side-by-side with dates and causes.
            </p>
          </div>
          <div className="p-5">
            <CheckCircle2 className="h-4 w-4 text-nyx-accent mb-3" />
            <h2 className="text-sm font-semibold">Citation Validation</h2>
            <p className="mt-1.5 text-xs text-nyx-muted leading-relaxed">
              Automated audit rejects fabricated IDs and verifies snippet support before publication.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
