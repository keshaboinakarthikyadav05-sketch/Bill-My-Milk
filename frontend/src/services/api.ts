import axios, { AxiosError, AxiosHeaders, InternalAxiosRequestConfig } from 'axios';
import type { User } from '../types';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || '/api/v1';

// Store ONLY the non-secret double-submit CSRF token and session hint in localStorage so reloads
// and multi-tab navigation can exchange the HttpOnly refresh cookie for a fresh in-memory access token.
// Refresh tokens and access tokens are NEVER stored in localStorage.
export const CSRF_STORAGE_KEY = 'billmymilk_csrf_refresh';
export const SESSION_HINT_KEY = 'billmymilk_has_session';

// Access token lives strictly in memory (never localStorage)
let inMemoryAccessToken: string | null = null;
let refreshPromise: Promise<RefreshResult> | null = null;
let onUnauthenticatedHandler: (() => void) | null = null;

export type RefreshResult =
  | { status: 'ok'; accessToken: string; user?: User }
  | { status: 'unauthenticated'; reason: string }
  | { status: 'network_error'; error: unknown };

export function registerAuthFailureHandler(handler: (() => void) | null) {
  onUnauthenticatedHandler = handler;
}

export function hasStoredSessionHint(): boolean {
  try {
    return Boolean(
      localStorage.getItem(CSRF_STORAGE_KEY) || localStorage.getItem(SESSION_HINT_KEY)
    );
  } catch {
    return false;
  }
}

export function setSessionTokens(accessToken: string | null, csrfToken?: string | null) {
  inMemoryAccessToken = accessToken;
  if (csrfToken !== undefined) {
    try {
      sessionStorage.removeItem(CSRF_STORAGE_KEY);
      sessionStorage.removeItem('dairyflow_csrf_refresh');
      localStorage.removeItem('dairyflow_csrf_refresh');
      localStorage.removeItem('dairyflow_has_session');
      if (csrfToken) {
        localStorage.setItem(CSRF_STORAGE_KEY, csrfToken);
        localStorage.setItem(SESSION_HINT_KEY, '1');
      } else {
        localStorage.removeItem(CSRF_STORAGE_KEY);
        localStorage.removeItem(SESSION_HINT_KEY);
      }
    } catch {
      // ignore storage errors in restricted contexts
    }
  }
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

export function clearSessionTokens() {
  inMemoryAccessToken = null;
  try {
    localStorage.removeItem(CSRF_STORAGE_KEY);
    localStorage.removeItem(SESSION_HINT_KEY);
    localStorage.removeItem('dairyflow_csrf_refresh');
    localStorage.removeItem('dairyflow_has_session');
    sessionStorage.removeItem(CSRF_STORAGE_KEY);
    sessionStorage.removeItem('dairyflow_csrf_refresh');
  } catch {
    // ignore storage errors
  }
}

function getStoredCsrfToken(): string | null {
  try {
    return localStorage.getItem(CSRF_STORAGE_KEY) || sessionStorage.getItem(CSRF_STORAGE_KEY);
  } catch {
    return null;
  }
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const headers = AxiosHeaders.from(config.headers);
  if (inMemoryAccessToken && !headers.get('Authorization')) {
    headers.set('Authorization', `Bearer ${inMemoryAccessToken}`);
  }
  const csrf = getStoredCsrfToken();
  if (csrf && config.url?.includes('/auth/')) {
    headers.set('X-CSRF-TOKEN', csrf);
  }
  config.headers = headers;
  return config;
});

export async function refreshAccessTokenDetailed(): Promise<RefreshResult> {
  if (refreshPromise) {
    return refreshPromise;
  }
  refreshPromise = (async (): Promise<RefreshResult> => {
    try {
      const csrf = getStoredCsrfToken();
      if (!csrf && !hasStoredSessionHint()) {
        return { status: 'unauthenticated', reason: 'no_session' };
      }
      const headers: Record<string, string> = {};
      if (csrf) {
        headers['X-CSRF-TOKEN'] = csrf;
      }
      const resp = await axios.post(
        `${API_BASE_URL}/auth/refresh`,
        {},
        { withCredentials: true, headers, timeout: 15000 }
      );
      const payload = resp.data?.data;
      if (payload?.access_token) {
        setSessionTokens(payload.access_token, payload.csrf_token);
        return {
          status: 'ok',
          accessToken: payload.access_token as string,
          user: payload.user as User | undefined,
        };
      }
      clearSessionTokens();
      onUnauthenticatedHandler?.();
      return { status: 'unauthenticated', reason: 'missing_access_token' };
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const status = err.response?.status;
        if (status === 401 || status === 403) {
          clearSessionTokens();
          onUnauthenticatedHandler?.();
          return {
            status: 'unauthenticated',
            reason:
              (err.response?.data as { code?: string } | undefined)?.code ||
              `HTTP_${status}`,
          };
        }
        // Network error, CORS cold-start failure, timeout, 429, or 5xx: preserve session hint
        return { status: 'network_error', error: err };
      }
      return { status: 'network_error', error: err };
    } finally {
      refreshPromise = null;
    }
  })();
  return refreshPromise;
}

export async function refreshAccessToken(): Promise<string | null> {
  const result = await refreshAccessTokenDetailed();
  return result.status === 'ok' ? result.accessToken : null;
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined;
    const url = originalRequest?.url || '';
    const isAuthBypassEndpoint =
      url.includes('/auth/login') ||
      url.includes('/auth/manager/login') ||
      url.includes('/auth/manager/recovery-request') ||
      url.includes('/auth/refresh') ||
      url.includes('/auth/logout') ||
      url.includes('/auth/admin-setup');

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !isAuthBypassEndpoint
    ) {
      originalRequest._retry = true;
      const result = await refreshAccessTokenDetailed();
      if (result.status === 'ok') {
        const headers = AxiosHeaders.from(originalRequest.headers);
        headers.set('Authorization', `Bearer ${result.accessToken}`);
        originalRequest.headers = headers;
        return api(originalRequest);
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiError(err: unknown, fallback = 'Request failed.'): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | { error?: string; details?: Record<string, string[]> }
      | undefined;
    if (data?.details && typeof data.details === 'object') {
      const firstKey = Object.keys(data.details)[0];
      const firstMsgs = data.details[firstKey];
      if (Array.isArray(firstMsgs) && firstMsgs.length > 0) {
        return `${firstKey}: ${firstMsgs[0]}`;
      }
    }
    if (data?.error) return data.error;
  }
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

export async function downloadBlobFromApi(url: string, fallbackFilename: string) {
  const resp = await api.get(url, { responseType: 'blob' });
  const disposition = resp.headers['content-disposition'] as string | undefined;
  let filename = fallbackFilename;
  if (disposition) {
    const match = disposition.match(/filename="?([^"]+)"?/i);
    if (match?.[1]) filename = match[1];
  }
  const blobUrl = URL.createObjectURL(resp.data);
  const a = document.createElement('a');
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}
