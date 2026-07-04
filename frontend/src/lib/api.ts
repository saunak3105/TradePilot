/**
 * Typed API client for the FastAPI backend.
 *
 * Token strategy (deliberate deviation from TDD's NextAuth):
 * - access token lives in memory (module-scoped), never persisted;
 * - refresh token lives in localStorage for the MVP shell — revisit before
 *   launch (httpOnly cookie issued by the backend is the hardened path);
 * - on 401 we attempt one silent refresh, then retry the request once.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8080";
const REFRESH_KEY = "tp_refresh_token";

let accessToken: string | null = null;

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  tier: "free" | "pro" | "premium";
  role: "user" | "admin";
  is_verified: boolean;
  created_at: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string
  ) {
    super(detail);
  }
}

function storeTokens(pair: TokenPair) {
  accessToken = pair.access_token;
  if (typeof window !== "undefined") {
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  }
}

export function clearTokens() {
  accessToken = null;
  if (typeof window !== "undefined") localStorage.removeItem(REFRESH_KEY);
}

export function hasSession(): boolean {
  return (
    accessToken !== null ||
    (typeof window !== "undefined" && localStorage.getItem(REFRESH_KEY) !== null)
  );
}

async function rawRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);

  const resp = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new ApiError(resp.status, body.detail ?? resp.statusText);
  }
  return resp.json() as Promise<T>;
}

let refreshPromise: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  const refresh =
    typeof window !== "undefined" ? localStorage.getItem(REFRESH_KEY) : null;
  if (!refresh) return false;
  // Deduplicate concurrent refresh attempts
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const pair = await rawRequest<TokenPair>("/api/v1/auth/refresh", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refresh }),
        });
        storeTokens(pair);
        return true;
      } catch {
        clearTokens();
        return false;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

/** Request with one silent refresh-and-retry on 401. */
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  try {
    return await rawRequest<T>(path, init);
  } catch (err) {
    if (err instanceof ApiError && err.status === 401 && (await tryRefresh())) {
      return rawRequest<T>(path, init);
    }
    throw err;
  }
}

// ---- Auth API ----

export const api = {
  async signup(email: string, password: string, fullName?: string): Promise<User> {
    return rawRequest<User>("/api/v1/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name: fullName ?? null }),
    });
  },

  async login(email: string, password: string): Promise<TokenPair> {
    const pair = await rawRequest<TokenPair>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    storeTokens(pair);
    return pair;
  },

  async logout(): Promise<void> {
    const refresh =
      typeof window !== "undefined" ? localStorage.getItem(REFRESH_KEY) : null;
    if (refresh) {
      await request("/api/v1/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refresh }),
      }).catch(() => undefined);
    }
    clearTokens();
  },

  async me(): Promise<User> {
    if (!accessToken) await tryRefresh();
    return request<User>("/api/v1/users/me");
  },
};
