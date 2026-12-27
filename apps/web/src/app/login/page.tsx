'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { useAuth } from '@/lib/auth';
import { ApiError } from '@/lib/api';
import { Button, ErrorBanner, FieldLabel, Panel, TextInput } from '@/components/ui/primitives';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      await login(values.email, values.password);
      router.push('/dashboard');
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Unable to sign in');
    }
  };

  return (
    <div className="min-h-screen bg-nyx-bg flex flex-col justify-center px-4">
      <div className="max-w-sm w-full mx-auto">
        <div className="mb-6">
          <Link href="/" className="inline-flex items-center gap-2 font-semibold text-sm">
            <span className="inline-flex h-5 w-5 items-center justify-center bg-nyx-text text-white font-mono text-[11px] rounded-[2px]">
              N
            </span>
            <span>Nyx</span>
          </Link>
          <h1 className="mt-4 font-serif text-2xl font-medium tracking-tight">
            Sign in to your research desk
          </h1>
          <p className="mt-1 text-xs text-nyx-muted">
            Access live investigations, verified reports, and source provenance.
          </p>
        </div>

        <Panel className="p-6">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {serverError ? <ErrorBanner message={serverError} /> : null}

            <div>
              <FieldLabel htmlFor="email">Email</FieldLabel>
              <TextInput
                id="email"
                type="email"
                autoComplete="email"
                placeholder="analyst@organization.com"
                {...register('email')}
              />
              {errors.email ? (
                <p className="mt-1 text-[11px] text-nyx-red">{errors.email.message}</p>
              ) : null}
            </div>

            <div>
              <FieldLabel htmlFor="password">Password</FieldLabel>
              <TextInput
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="••••••••"
                {...register('password')}
              />
              {errors.password ? (
                <p className="mt-1 text-[11px] text-nyx-red">{errors.password.message}</p>
              ) : null}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>
        </Panel>

        <p className="mt-4 text-center text-xs text-nyx-muted">
          New to Nyx?{' '}
          <Link href="/register" className="text-nyx-accent font-medium hover:underline">
            Create an analyst account
          </Link>
        </p>
      </div>
    </div>
  );
}
