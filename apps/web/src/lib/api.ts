const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

const ACCESS_KEY = 'nyx_access_token';
const REFRESH_KEY = 'nyx_refresh_token';

export class ApiError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown>;

  constructor(message: string, status: number, code = 'API_ERROR', details: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredTokens(): { access: string | null; refresh: string | null } {
  if (typeof window === 'undefined') {
    return { access: null, refresh: null };
  }
  return {
    access: window.localStorage.getItem(ACCESS_KEY),
    refresh: window.localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(access: string, refresh: string): void {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(ACCESS_KEY, access);
  window.localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearStoredTokens(): void {
  if (typeof window === 'undefined') return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

async function tryRefreshToken(): Promise<string | null> {
  const { refresh } = getStoredTokens();
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/api/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) {
      clearStoredTokens();
      return null;
    }
    const data = (await res.json()) as { access_token: string; refresh_token: string };
    setStoredTokens(data.access_token, data.refresh_token);
    return data.access_token;
  } catch {
    return null;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth = false, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);
  if (!headers.has('Content-Type') && rest.body && !(rest.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }

  if (!skipAuth) {
    const { access } = getStoredTokens();
    if (access) {
      headers.set('Authorization', `Bearer ${access}`);
    }
  }

  let response = await fetch(`${API_BASE}${path}`, { ...rest, headers });

  if (response.status === 401 && !skipAuth) {
    const newAccess = await tryRefreshToken();
    if (newAccess) {
      headers.set('Authorization', `Bearer ${newAccess}`);
      response = await fetch(`${API_BASE}${path}`, { ...rest, headers });
    }
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = 'HTTP_ERROR';
    let details: Record<string, unknown> = {};
    try {
      const errBody = (await response.json()) as {
        error?: { code?: string; message?: string; details?: Record<string, unknown> };
      };
      if (errBody.error) {
        message = errBody.error.message ?? message;
        code = errBody.error.code ?? code;
        details = errBody.error.details ?? {};
      }
    } catch {
      // Non-JSON error body
    }
    throw new ApiError(message, response.status, code, details);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function buildSseEventsUrl(sessionId: string): string {
  const { access } = getStoredTokens();
  const params = new URLSearchParams();
  if (access) params.set('token', access);
  return `${API_BASE}/api/research/${sessionId}/events?${params.toString()}`;
}

export async function downloadReportExport(
  reportId: string,
  format: 'markdown' | 'pdf',
  filename: string,
  shareToken?: string | null,
  lang?: string
): Promise<void> {
  const { access } = getStoredTokens();
  const params = new URLSearchParams({ format });
  if (shareToken) params.set('share_token', shareToken);
  if (lang) params.set('lang', lang);

  const headers = new Headers();
  if (access) headers.set('Authorization', `Bearer ${access}`);

  const response = await fetch(`${API_BASE}/api/reports/${reportId}/export?${params.toString()}`, {
    headers,
  });
  if (!response.ok) {
    throw new ApiError('Export download failed', response.status);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
