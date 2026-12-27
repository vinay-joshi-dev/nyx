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

const registerSchema = z.object({
  fullName: z.string().min(2, 'Enter your full name'),
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const { register: registerAccount } = useAuth();
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      await registerAccount(values.email, values.fullName, values.password);
      router.push('/dashboard');
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Unable to register');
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
            Create a research workspace
          </h1>
          <p className="mt-1 text-xs text-nyx-muted">
            Provision your isolated research desk and encrypted provider vault.
          </p>
        </div>

        <Panel className="p-6">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {serverError ? <ErrorBanner message={serverError} /> : null}

            <div>
              <FieldLabel htmlFor="fullName">Full name</FieldLabel>
              <TextInput
                id="fullName"
                type="text"
                placeholder="Dr. Aanya Sharma"
                {...register('fullName')}
              />
              {errors.fullName ? (
                <p className="mt-1 text-[11px] text-nyx-red">{errors.fullName.message}</p>
              ) : null}
            </div>

            <div>
              <FieldLabel htmlFor="email">Work email</FieldLabel>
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
                autoComplete="new-password"
                placeholder="Minimum 8 characters"
                {...register('password')}
              />
              {errors.password ? (
                <p className="mt-1 text-[11px] text-nyx-red">{errors.password.message}</p>
              ) : null}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? 'Provisioning workspace...' : 'Create workspace'}
            </Button>
          </form>
        </Panel>

        <p className="mt-4 text-center text-xs text-nyx-muted">
          Already registered?{' '}
          <Link href="/login" className="text-nyx-accent font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
