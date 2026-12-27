'use client';

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { apiFetch, clearStoredTokens, getStoredTokens, setStoredTokens } from '@/lib/api';
import type { TokenResponse, User, Workspace } from '@/types/nyx';

interface AuthContextValue {
  user: User | null;
  workspace: Workspace | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 1,
    },
  },
});

export function Providers({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshProfile = useCallback(async () => {
    const { access } = getStoredTokens();
    if (!access) {
      setUser(null);
      setWorkspace(null);
      setIsLoading(false);
      return;
    }
    try {
      const me = await apiFetch<{ user: User; workspace: Workspace | null }>('/api/auth/me');
      setUser(me.user);
      setWorkspace(me.workspace);
    } catch {
      clearStoredTokens();
      setUser(null);
      setWorkspace(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await apiFetch<TokenResponse>('/api/auth/login', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setWorkspace(data.workspace);
    queryClient.clear();
  }, []);

  const register = useCallback(async (email: string, fullName: string, password: string) => {
    const data = await apiFetch<TokenResponse>('/api/auth/register', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify({ email, full_name: fullName, password }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setWorkspace(data.workspace);
    queryClient.clear();
  }, []);

  const logout = useCallback(async () => {
    const { refresh } = getStoredTokens();
    try {
      await apiFetch('/api/auth/logout', {
        method: 'POST',
        body: JSON.stringify(refresh ? { refresh_token: refresh } : {}),
      });
    } catch {
      // Clear local session regardless
    }
    clearStoredTokens();
    setUser(null);
    setWorkspace(null);
    queryClient.clear();
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider
        value={{ user, workspace, isLoading, login, register, logout, refreshProfile }}
      >
        {children}
      </AuthContext.Provider>
    </QueryClientProvider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside Providers');
  }
  return ctx;
}
