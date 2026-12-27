import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
import type { SessionStatus } from '@/types/nyx';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md';
}

export function Button({
  variant = 'primary',
  size = 'md',
  className,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-1.5 font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-nyx-accent/30 disabled:cursor-not-allowed disabled:opacity-50',
        size === 'sm' ? 'h-7 px-2.5 text-xs rounded-[3px]' : 'h-9 px-3.5 text-sm rounded-[4px]',
        variant === 'primary' && 'bg-nyx-accent text-white hover:bg-nyx-accent-hover',
        variant === 'secondary' &&
          'border border-nyx-border bg-nyx-surface text-nyx-text hover:bg-nyx-subtle',
        variant === 'ghost' && 'text-nyx-muted hover:bg-nyx-subtle hover:text-nyx-text',
        variant === 'danger' &&
          'border border-nyx-red/30 bg-nyx-red-soft text-nyx-red hover:bg-nyx-red hover:text-white',
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function Panel({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn('border border-nyx-border bg-nyx-surface rounded-[4px]', className)}>
      {children}
    </div>
  );
}

export function StatusTag({ status }: { status: SessionStatus | string }) {
  const styles: Record<string, string> = {
    completed: 'border-nyx-accent/30 bg-nyx-accent-soft text-nyx-accent',
    supported: 'border-nyx-accent/30 bg-nyx-accent-soft text-nyx-accent',
    running: 'border-nyx-accent/40 bg-nyx-accent-soft text-nyx-accent',
    queued: 'border-nyx-border bg-nyx-subtle text-nyx-text',
    awaiting_approval: 'border-nyx-amber/35 bg-nyx-amber-soft text-nyx-amber',
    partially_supported: 'border-nyx-amber/35 bg-nyx-amber-soft text-nyx-amber',
    paused: 'border-nyx-amber/35 bg-nyx-amber-soft text-nyx-amber',
    failed: 'border-nyx-red/30 bg-nyx-red-soft text-nyx-red',
    contradicted: 'border-nyx-red/30 bg-nyx-red-soft text-nyx-red',
    cancelled: 'border-nyx-border bg-nyx-subtle text-nyx-muted',
    unverified: 'border-nyx-border bg-nyx-subtle text-nyx-muted',
    draft: 'border-nyx-border bg-nyx-subtle text-nyx-muted',
  };

  return (
    <span
      className={cn(
        'inline-flex items-center border px-1.5 py-0.5 font-mono text-[11px] uppercase tracking-wider rounded-[2px]',
        styles[status] ?? 'border-nyx-border bg-nyx-subtle text-nyx-muted'
      )}
    >
      {status.replaceAll('_', ' ')}
    </span>
  );
}

export function FieldLabel({
  htmlFor,
  children,
}: {
  htmlFor?: string;
  children: React.ReactNode;
}) {
  return (
    <label htmlFor={htmlFor} className="block text-xs font-medium text-nyx-text mb-1.5">
      {children}
    </label>
  );
}

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={cn(
        'w-full h-9 border border-nyx-border bg-nyx-surface px-3 text-sm text-nyx-text placeholder:text-nyx-muted/70 rounded-[3px] focus:border-nyx-accent focus:outline-none',
        props.className
      )}
    />
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="border border-nyx-red/30 bg-nyx-red-soft px-3 py-2 text-xs text-nyx-red rounded-[3px]"
    >
      {message}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="border border-dashed border-nyx-border bg-nyx-surface px-6 py-10 text-center rounded-[4px]">
      <p className="text-sm font-medium text-nyx-text">{title}</p>
      <p className="mt-1 text-xs text-nyx-muted max-w-md mx-auto">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
