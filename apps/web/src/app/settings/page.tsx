'use client';

import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Trash2 } from 'lucide-react';
import { AppShell } from '@/components/layout/AppShell';
import { Button, ErrorBanner, FieldLabel, Panel, TextInput } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type { SettingsOverview } from '@/types/nyx';

export default function SettingsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['settings'],
    queryFn: () => apiFetch<SettingsOverview>('/api/settings'),
    enabled: Boolean(user),
  });

  const [providerInput, setProviderInput] = useState('google_gemini');
  const [keyLabel, setKeyLabel] = useState('default');
  const [rawApiKey, setRawApiKey] = useState('');

  const updateSettingsMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      apiFetch<SettingsOverview>('/api/settings', {
        method: 'PUT',
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setMessage('Configuration saved.');
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const addKeyMutation = useMutation({
    mutationFn: () =>
      apiFetch('/api/settings/api-keys', {
        method: 'POST',
        body: JSON.stringify({
          provider: providerInput,
          label: keyLabel,
          api_key: rawApiKey,
        }),
      }),
    onSuccess: () => {
      setRawApiKey('');
      setMessage('API key encrypted and stored.');
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const deleteKeyMutation = useMutation({
    mutationFn: (keyId: string) =>
      apiFetch(`/api/settings/api-keys/${keyId}`, { method: 'DELETE' }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
  });

  const handleSettingsSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    updateSettingsMutation.mutate({
      full_name: String(form.get('full_name') ?? ''),
      default_provider: String(form.get('default_provider') ?? 'google_gemini'),
      default_depth: String(form.get('default_depth') ?? 'standard'),
      default_report_language: String(form.get('default_report_language') ?? 'en'),
      default_max_sources: Number(form.get('default_max_sources') ?? 12),
      planning_model: String(form.get('planning_model') ?? 'gemini-3.5-flash-lite'),
      query_model: String(form.get('query_model') ?? 'gemini-3.5-flash-lite'),
      extraction_model: String(form.get('extraction_model') ?? 'gemini-3.5-flash-lite'),
      verification_model: String(form.get('verification_model') ?? 'gemini-3.5-flash-lite'),
      synthesis_model: String(form.get('synthesis_model') ?? 'gemini-3.5-flash-lite'),
      data_retention_days: Number(form.get('data_retention_days') ?? 90),
      allow_langsmith_tracing: form.get('allow_langsmith_tracing') === 'on',
    });
  };

  return (
    <AppShell title="Workspace & Provider Settings">
      <div className="max-w-4xl mx-auto space-y-6">
        {errorMsg ? <ErrorBanner message={errorMsg} /> : null}
        {message ? (
          <div className="border border-nyx-accent/30 bg-nyx-accent-soft px-3 py-2 text-xs text-nyx-accent rounded-[3px]">
            {message}
          </div>
        ) : null}

        {isLoading || !data ? (
          <Panel className="p-6 font-mono text-xs text-nyx-muted">Loading settings...</Panel>
        ) : (
          <>
            {/* Usage Summary */}
            <Panel className="p-4 grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <p className="font-mono text-[11px] uppercase text-nyx-muted">Total Sessions</p>
                <p className="mt-1 font-mono text-lg font-semibold">{data.usage.total_sessions}</p>
              </div>
              <div>
                <p className="font-mono text-[11px] uppercase text-nyx-muted">Input Tokens</p>
                <p className="mt-1 font-mono text-lg font-semibold">
                  {data.usage.tokens_input.toLocaleString()}
                </p>
              </div>
              <div>
                <p className="font-mono text-[11px] uppercase text-nyx-muted">Output Tokens</p>
                <p className="mt-1 font-mono text-lg font-semibold">
                  {data.usage.tokens_output.toLocaleString()}
                </p>
              </div>
              <div>
                <p className="font-mono text-[11px] uppercase text-nyx-muted">Est. Spend (USD)</p>
                <p className="mt-1 font-mono text-lg font-semibold">
                  ${data.usage.estimated_cost_usd.toFixed(4)}
                </p>
              </div>
            </Panel>

            {/* Encrypted API Key Vault */}
            <Panel className="p-6 space-y-4">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-nyx-accent" />
                <h2 className="text-sm font-semibold">Encrypted Provider API Keys</h2>
              </div>
              <p className="text-xs text-nyx-muted">
                Keys are encrypted at rest with Fernet AES-128-CBC + HMAC and never returned in API
                responses or logs.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
                <div>
                  <FieldLabel>Provider</FieldLabel>
                  <select
                    value={providerInput}
                    onChange={(e) => setProviderInput(e.target.value)}
                    className="w-full h-9 border border-nyx-border bg-nyx-surface px-2.5 text-sm rounded-[3px]"
                  >
                    <option value="google_gemini">Google Gemini</option>
                    <option value="openai">OpenAI</option>
                    <option value="groq">Groq</option>
                    <option value="tavily">Tavily Search</option>
                    <option value="openai_compatible">OpenAI-Compatible</option>
                  </select>
                </div>
                <div>
                  <FieldLabel>Label</FieldLabel>
                  <TextInput value={keyLabel} onChange={(e) => setKeyLabel(e.target.value)} />
                </div>
                <div>
                  <FieldLabel>API Key</FieldLabel>
                  <TextInput
                    type="password"
                    placeholder="Paste secret key..."
                    value={rawApiKey}
                    onChange={(e) => setRawApiKey(e.target.value)}
                  />
                </div>
                <Button
                  type="button"
                  disabled={rawApiKey.length < 8 || addKeyMutation.isPending}
                  onClick={() => addKeyMutation.mutate()}
                >
                  Save key
                </Button>
              </div>

              {data.api_keys.length > 0 ? (
                <div className="border border-nyx-border divide-y divide-nyx-border rounded-[3px]">
                  {data.api_keys.map((k) => (
                    <div key={k.id} className="px-3.5 py-2.5 flex items-center justify-between text-xs">
                      <div className="flex items-center gap-3">
                        <span className="font-mono font-semibold">{k.provider}</span>
                        <span className="text-nyx-muted">{k.label}</span>
                        <span className="font-mono bg-nyx-subtle px-1.5 py-0.5 rounded-[2px]">
                          {k.key_fingerprint}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => deleteKeyMutation.mutate(k.id)}
                        className="text-nyx-muted hover:text-nyx-red"
                        title="Revoke key"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              ) : null}
            </Panel>

            {/* Profile, LLM Stage Models & Research Defaults */}
            <Panel className="p-6">
              <form onSubmit={handleSettingsSubmit} className="space-y-4">
                <h2 className="text-sm font-semibold">Profile, Model Routing & Research Defaults</h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <FieldLabel htmlFor="full_name">Analyst Name</FieldLabel>
                    <TextInput id="full_name" name="full_name" defaultValue={data.full_name} />
                  </div>
                  <div>
                    <FieldLabel htmlFor="default_provider">Default LLM Provider</FieldLabel>
                    <select
                      id="default_provider"
                      name="default_provider"
                      defaultValue={data.settings.default_provider}
                      className="w-full h-9 border border-nyx-border bg-nyx-surface px-2.5 text-sm rounded-[3px]"
                    >
                      <option value="google_gemini">Google Gemini</option>
                      <option value="openai">OpenAI</option>
                      <option value="groq">Groq</option>
                      <option value="openai_compatible">OpenAI-Compatible</option>
                    </select>
                  </div>
                  <div>
                    <FieldLabel htmlFor="default_depth">Default Research Depth</FieldLabel>
                    <select
                      id="default_depth"
                      name="default_depth"
                      defaultValue={data.settings.default_depth}
                      className="w-full h-9 border border-nyx-border bg-nyx-surface px-2.5 text-sm rounded-[3px]"
                    >
                      <option value="quick">Quick</option>
                      <option value="standard">Standard</option>
                      <option value="deep">Deep</option>
                    </select>
                  </div>
                  <div>
                    <FieldLabel htmlFor="default_report_language">Default Report Language</FieldLabel>
                    <select
                      id="default_report_language"
                      name="default_report_language"
                      defaultValue={data.settings.default_report_language}
                      className="w-full h-9 border border-nyx-border bg-nyx-surface px-2.5 text-sm rounded-[3px]"
                    >
                      <option value="en">English</option>
                      <option value="hi">हिन्दी (Hindi)</option>
                    </select>
                  </div>
                  <div>
                    <FieldLabel htmlFor="default_max_sources">Default Max Sources</FieldLabel>
                    <TextInput
                      id="default_max_sources"
                      name="default_max_sources"
                      type="number"
                      min={3}
                      max={50}
                      defaultValue={data.settings.default_max_sources}
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="planning_model">Planning Model</FieldLabel>
                    <TextInput
                      id="planning_model"
                      name="planning_model"
                      defaultValue={data.settings.planning_model}
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="query_model">Query Generation Model</FieldLabel>
                    <TextInput
                      id="query_model"
                      name="query_model"
                      defaultValue={data.settings.query_model}
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="extraction_model">Extraction & Quality Model</FieldLabel>
                    <TextInput
                      id="extraction_model"
                      name="extraction_model"
                      defaultValue={data.settings.extraction_model}
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="verification_model">Cross-Verification Model</FieldLabel>
                    <TextInput
                      id="verification_model"
                      name="verification_model"
                      defaultValue={data.settings.verification_model}
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="synthesis_model">Synthesis Model</FieldLabel>
                    <TextInput
                      id="synthesis_model"
                      name="synthesis_model"
                      defaultValue={data.settings.synthesis_model}
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="data_retention_days">Data Retention (days)</FieldLabel>
                    <TextInput
                      id="data_retention_days"
                      name="data_retention_days"
                      type="number"
                      min={7}
                      max={3650}
                      defaultValue={data.settings.data_retention_days}
                    />
                  </div>
                </div>

                <div className="flex items-center gap-2 pt-2">
                  <input
                    id="allow_langsmith_tracing"
                    name="allow_langsmith_tracing"
                    type="checkbox"
                    defaultChecked={data.settings.allow_langsmith_tracing}
                    className="h-4 w-4 accent-nyx-accent"
                  />
                  <label htmlFor="allow_langsmith_tracing" className="text-xs text-nyx-text">
                    Enable optional LangSmith workflow tracing when server credentials are set
                  </label>
                </div>

                <div className="pt-2">
                  <Button type="submit" disabled={updateSettingsMutation.isPending}>
                    Save settings
                  </Button>
                </div>
              </form>
            </Panel>
          </>
        )}
      </div>
    </AppShell>
  );
}
