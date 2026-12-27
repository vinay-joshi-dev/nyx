'use client';

import React, { useEffect } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  Database,
  FileText,
  LayoutGrid,
  LogOut,
  Plus,
  Settings,
  Terminal,
} from 'lucide-react';
import { useAuth } from '@/lib/auth';
import { cn } from '@/components/ui/primitives';

const NAV_ITEMS = [
  { href: '/dashboard', label: 'Desk', icon: LayoutGrid },
  { href: '/research/new', label: 'New Brief', icon: Plus },
  { href: '/sources', label: 'Sources', icon: Database },
  { href: '/settings', label: 'Settings', icon: Settings },
];

export function AppShell({
  children,
  title,
  actions,
}: {
  children: React.ReactNode;
  title?: string;
  actions?: React.ReactNode;
}) {
  const { user, workspace, isLoading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login');
    }
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-nyx-bg">
        <div className="font-mono text-xs text-nyx-muted tracking-wider uppercase">
          Loading Nyx Workspace...
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-nyx-bg text-nyx-text">
      <header className="sticky top-0 z-30 h-12 border-b border-nyx-border bg-nyx-surface/95 backdrop-blur-sm">
        <div className="max-w-[1480px] mx-auto h-full px-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <Link href="/dashboard" className="flex items-center gap-2 font-semibold tracking-tight">
              <span className="inline-flex h-5 w-5 items-center justify-center border border-nyx-text bg-nyx-text text-white font-mono text-[11px] rounded-[2px]">
                N
              </span>
              <span className="text-sm font-semibold">Nyx</span>
              <span className="hidden sm:inline font-mono text-[11px] text-nyx-muted border-l border-nyx-border pl-2">
                {workspace?.name ?? 'Research Desk'}
              </span>
            </Link>

            <nav className="flex items-center gap-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active =
                  pathname === item.href ||
                  (item.href !== '/dashboard' && pathname.startsWith(item.href));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      'inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-[3px] transition-colors',
                      active
                        ? 'bg-nyx-subtle text-nyx-text'
                        : 'text-nyx-muted hover:text-nyx-text hover:bg-nyx-subtle/60'
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {actions}
            <div className="hidden md:flex items-center gap-2 border-l border-nyx-border pl-3 text-xs text-nyx-muted">
              <Terminal className="h-3.5 w-3.5" />
              <span className="font-mono text-[11px]">{user.email}</span>
            </div>
            <button
              type="button"
              onClick={() => void logout().then(() => router.push('/login'))}
              title="Sign out"
              className="inline-flex items-center gap-1 px-2 py-1 text-xs text-nyx-muted hover:text-nyx-text rounded-[3px] hover:bg-nyx-subtle"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      {title ? (
        <div className="border-b border-nyx-border bg-nyx-surface">
          <div className="max-w-[1480px] mx-auto px-4 py-3 flex items-center justify-between">
            <h1 className="font-serif text-xl font-medium tracking-tight text-nyx-text">
              {title}
            </h1>
            <div className="flex items-center gap-2 font-mono text-[11px] text-nyx-muted">
              <FileText className="h-3.5 w-3.5" />
              <span>EVIDENCE-FIRST INTELLIGENCE</span>
            </div>
          </div>
        </div>
      ) : null}

      <main className="flex-1 max-w-[1480px] w-full mx-auto px-4 py-5">{children}</main>
    </div>
  );
}
