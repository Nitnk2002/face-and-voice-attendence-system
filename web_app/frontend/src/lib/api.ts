/**
 * Dynamic API URL resolver and authenticated fetch client.
 */

export type PortalRole = "admin" | "teacher" | "student";

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  role: PortalRole;
  custom_id?: string | null;
}

export function isLocalHostUrl(urlStr: string): boolean {
  try {
    const u = new URL(urlStr);
    return (
      u.hostname === "localhost" ||
      u.hostname === "127.0.0.1" ||
      u.hostname.startsWith("192.168.") ||
      u.hostname.startsWith("10.") ||
      u.hostname.startsWith("177.")
    );
  } catch {
    return urlStr.startsWith("/");
  }
}

export const getApiUrl = (endpoint: string = ""): string => {
  let clean = (endpoint || "").trim();
  if (!clean.startsWith("/")) {
    clean = `/${clean}`;
  }
  if (clean.startsWith("/v1")) {
    clean = `/api${clean}`;
  }

  const base = (process.env.NEXT_PUBLIC_API_URL || "").trim();
  if (base && base.startsWith("http")) {
    const normalizedBase = base.replace(/\/$/, "");
    // When running in the browser against a local backend, match the browser's hostname
    // (or route via Next.js /api rewrite) so localhost vs 127.0.0.1 vs LAN IP never breaks.
    if (typeof window !== "undefined" && isLocalHostUrl(normalizedBase)) {
      try {
        const parsed = new URL(normalizedBase);
        const browserHost = window.location.hostname;
        if (browserHost && parsed.hostname !== browserHost) {
          parsed.hostname = browserHost;
          return `${parsed.toString().replace(/\/$/, "")}${clean}`;
        }
      } catch {
        // Fallback to normalizedBase below
      }
    }
    return `${normalizedBase}${clean}`;
  }
  return clean;
};

export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export function getDashboardPathForRole(role: string): string {
  if (role === "admin") return "/admin/dashboard";
  if (role === "student") return "/student/dashboard";
  return "/dashboard";
}

export function getLoginPathForRole(role: string): string {
  if (role === "admin") return "/admin/login";
  if (role === "student") return "/student/login";
  return "/login";
}

/**
 * Validates an internal return destination (?next=...) to prevent open redirects
 * and ensure the user is only routed to a portal matching their authoritative role.
 */
export function validateReturnUrl(nextUrl: string | null | undefined, role: PortalRole): string {
  const fallback = getDashboardPathForRole(role);
  if (!nextUrl) return fallback;
  const trimmed = nextUrl.trim();
  // Must be a single leading-slash internal path (block //evil.com, http://, javascript:)
  if (!trimmed.startsWith("/") || trimmed.startsWith("//") || trimmed.includes("://")) {
    return fallback;
  }
  if (role === "admin" && trimmed.startsWith("/admin") && !trimmed.startsWith("/admin/login")) {
    return trimmed;
  }
  if (role === "teacher" && trimmed.startsWith("/dashboard")) {
    return trimmed;
  }
  if (role === "student" && trimmed.startsWith("/student") && !trimmed.startsWith("/student/login")) {
    return trimmed;
  }
  return fallback;
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("access_token") || localStorage.getItem("admin_token");
}

function setPortalRoleCookie(role: PortalRole): void {
  if (typeof document === "undefined") return;
  const secure = typeof window !== "undefined" && window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `apni_portal_role=${role}; Path=/; Max-Age=${7 * 24 * 60 * 60}; SameSite=Lax${secure}`;
}

function clearPortalRoleCookie(): void {
  if (typeof document === "undefined") return;
  document.cookie = "apni_portal_role=; Path=/; Max-Age=0; SameSite=Lax";
}

export function setPortalSession(accessToken: string, role: PortalRole, user?: Partial<AuthUser>): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("access_token", accessToken);
  localStorage.setItem("user_role", role);
  if (role === "admin") {
    localStorage.setItem("admin_token", accessToken);
    localStorage.setItem("admin_role", "admin");
  } else {
    localStorage.removeItem("admin_token");
    localStorage.removeItem("admin_role");
  }
  if (user?.name) localStorage.setItem("user_name", user.name);
  if (user?.email) localStorage.setItem("user_email", user.email);
  setPortalRoleCookie(role);
}

export function clearPortalSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem("access_token");
  localStorage.removeItem("admin_token");
  localStorage.removeItem("admin_role");
  localStorage.removeItem("user_role");
  localStorage.removeItem("user_name");
  localStorage.removeItem("user_email");
  clearPortalRoleCookie();
}

export function getAuthHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    "X-Requested-With": "XMLHttpRequest",
    ...(extra || {}),
  };
  const token = getAccessToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

export interface BackendHealthStatus {
  online: boolean;
  url: string;
  latencyMs?: number;
  error?: string;
}

let _inFlightHealthProbe: Promise<BackendHealthStatus> | null = null;

export const checkBackendHealth = async (): Promise<BackendHealthStatus> => {
  if (_inFlightHealthProbe) {
    return _inFlightHealthProbe;
  }

  const run = async (): Promise<BackendHealthStatus> => {
    const primaryUrl = getApiUrl("/api/health");
    const isLocal = isLocalHostUrl(primaryUrl);
    // Render free-tier cold starts take ~30-50s; give remote URLs 55s so the wake-up succeeds on first visit.
    const timeoutMs = isLocal ? 8000 : 55000;
    const start = Date.now();

    const probe = async (targetUrl: string, ms: number): Promise<BackendHealthStatus> => {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), ms);
      try {
        const res = await fetch(targetUrl, {
          method: "GET",
          signal: controller.signal,
          cache: "no-store",
        });
        if (res.ok) {
          return { online: true, url: targetUrl, latencyMs: Date.now() - start };
        }
        return { online: false, url: targetUrl, error: `HTTP ${res.status}: ${res.statusText}` };
      } finally {
        clearTimeout(timeoutId);
      }
    };

    try {
      const first = await probe(primaryUrl, timeoutMs);
      if (first.online) return first;
      // Fallback to same-origin Next.js /api rewrite if direct URL failed (e.g. CORS or host mismatch)
      if (typeof window !== "undefined" && primaryUrl.startsWith("http")) {
        try {
          const proxied = await probe("/api/health", timeoutMs);
          if (proxied.online) return proxied;
        } catch {
          // Return primary error below
        }
      }
      return first;
    } catch (err: unknown) {
      if (typeof window !== "undefined" && primaryUrl.startsWith("http")) {
        try {
          const proxied = await probe("/api/health", timeoutMs);
          if (proxied.online) return proxied;
        } catch {
          // Ignore fallback failure
        }
      }
      const e = err as { name?: string; message?: string };
      return {
        online: false,
        url: primaryUrl,
        error: e?.name === "AbortError" ? `Timed out after ${Math.round(timeoutMs / 1000)}s` : e?.message || "Unreachable",
      };
    }
  };

  _inFlightHealthProbe = run().finally(() => {
    _inFlightHealthProbe = null;
  });
  return _inFlightHealthProbe;
};

/**
 * Refreshes active session via HttpOnly refresh cookie (`credentials: "include"`).
 */
export const refreshSessionToken = async (): Promise<string | null> => {
  if (typeof window === "undefined") return null;

  try {
    const res = await fetch(getApiUrl("/api/v1/auth/refresh"), {
      method: "POST",
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "include",
    });

    if (!res.ok) return null;

    const data = await res.json();
    if (data.access_token && data.role) {
      setPortalSession(data.access_token, data.role as PortalRole, data.user);
      return data.access_token;
    }
  } catch {
    // Transient network error; do not forcibly log out while offline
  }
  return null;
};

/**
 * Authenticated fetch wrapper: attaches Bearer token + HttpOnly refresh credentials,
 * and retries once automatically if a 401 triggers a successful token refresh.
 */
export const authFetch = async (endpoint: string, init: RequestInit = {}): Promise<Response> => {
  const headers = new Headers(init.headers);
  if (!headers.has("X-Requested-With")) {
    headers.set("X-Requested-With", "XMLHttpRequest");
  }
  const token = getAccessToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let res = await fetch(getApiUrl(endpoint), {
    ...init,
    headers,
    credentials: "include",
  });

  if (res.status === 401) {
    const renewed = await refreshSessionToken();
    if (renewed) {
      headers.set("Authorization", `Bearer ${renewed}`);
      res = await fetch(getApiUrl(endpoint), {
        ...init,
        headers,
        credentials: "include",
      });
    }
  }

  return res;
};

/**
 * Revokes ONLY the current browser's server session and clears local session state.
 */
export const logoutSession = async (): Promise<void> => {
  try {
    await fetch(getApiUrl("/api/v1/auth/logout"), {
      method: "POST",
      credentials: "include",
      headers: getAuthHeaders(),
    });
  } catch {
    // Proceed to clear local session even if backend is unreachable
  } finally {
    clearPortalSession();
  }
};

export const formatFetchError = (err: unknown, endpoint: string = ""): string => {
  const target = getApiUrl(endpoint);
  const e = err as { name?: string; message?: string };
  const msg = e?.message || "";
  const isNetworkFailure =
    e?.name === "TypeError" ||
    msg.toLowerCase().includes("failed to fetch") ||
    msg.toLowerCase().includes("networkerror") ||
    msg.toLowerCase().includes("load failed");

  if (isNetworkFailure) {
    if (isLocalHostUrl(target)) {
      return `Cannot connect to local backend (${target}). Make sure FastAPI is running on port 8000 (uvicorn main:app --host 0.0.0.0 --port 8000).`;
    }
    return `Cannot connect to backend (${target}). Render free-tier instances sleep when idle and take ~45 seconds to spin up. Please wait a moment and retry.`;
  }
  return msg || "An unexpected error occurred.";
};
