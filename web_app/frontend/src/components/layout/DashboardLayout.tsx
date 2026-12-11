"use client";

import React, { useState, useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import { Sidebar, UserRole } from "./Sidebar";
import { Topbar } from "./Topbar";
import { CommandPalette } from "./CommandPalette";
import {
  authFetch,
  clearPortalSession,
  getAccessToken,
  getDashboardPathForRole,
  getLoginPathForRole,
  PortalRole,
  refreshSessionToken,
  setPortalSession,
} from "@/lib/api";

interface DashboardLayoutProps {
  children: React.ReactNode;
  role: UserRole;
  title?: string;
}

export function DashboardLayout({ children, role, title }: DashboardLayoutProps) {
  const router = useRouter();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [userName, setUserName] = useState("Academic User");
  const [authorized, setAuthorized] = useState(false);

  // Global Ctrl+K / Cmd+K Command Palette shortcut
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Authoritative server-backed session & role verification
  useEffect(() => {
    let cancelled = false;

    const verifySession = async () => {
      if (typeof window === "undefined") return;

      let token = getAccessToken();
      if (!token) {
        // Try refreshing via HttpOnly cookie before redirecting
        token = await refreshSessionToken();
      }

      if (!token) {
        if (!cancelled) {
          clearPortalSession();
          const next = pathname ? `?next=${encodeURIComponent(pathname)}` : "";
          router.replace(`${getLoginPathForRole(role)}${next}`);
        }
        return;
      }

      try {
        const res = await authFetch("/api/v1/auth/me", { method: "GET", cache: "no-store" });
        if (!res.ok) {
          if (!cancelled) {
            clearPortalSession();
            const next = pathname ? `?next=${encodeURIComponent(pathname)}` : "";
            router.replace(`${getLoginPathForRole(role)}${next}`);
          }
          return;
        }

        const data = await res.json();
        const user = data?.user;
        if (!user || !user.role) {
          if (!cancelled) {
            clearPortalSession();
            router.replace(getLoginPathForRole(role));
          }
          return;
        }

        // Sync latest authoritative user details and portal cookie
        const activeToken = getAccessToken();
        if (activeToken) {
          setPortalSession(activeToken, user.role as PortalRole, user);
        }

        if (user.role !== role) {
          if (!cancelled) {
            router.replace(getDashboardPathForRole(user.role));
          }
          return;
        }

        if (!cancelled) {
          setUserName(user.name || user.email?.split("@")[0] || "Academic User");
          setAuthorized(true);
        }
      } catch {
        // Network offline fallback: do not grant unverified access if token missing/expired
        if (!cancelled) {
          const fallbackName = localStorage.getItem("user_name");
          if (fallbackName) setUserName(fallbackName);
          const storedRole = localStorage.getItem("user_role");
          if (storedRole === role) {
            setAuthorized(true);
          } else {
            router.replace(getLoginPathForRole(role));
          }
        }
      }
    };

    verifySession();

    const enforceAuthOnNavigation = (event?: Event) => {
      if (typeof window === "undefined") return;
      const persisted = Boolean((event as PageTransitionEvent | undefined)?.persisted);
      const hasRoleCookie = document.cookie.split(";").some((c) => c.trim().startsWith("apni_portal_role="));
      if (!getAccessToken() || !hasRoleCookie) {
        setAuthorized(false);
        clearPortalSession();
        window.location.replace(getLoginPathForRole(role));
        return;
      }
      if (persisted) {
        setAuthorized(false);
        verifySession();
      }
    };

    const handleStorage = (e: StorageEvent) => {
      if (e.key === "access_token" && !e.newValue) {
        setAuthorized(false);
        clearPortalSession();
        window.location.replace(getLoginPathForRole(role));
      }
    };

    window.addEventListener("pageshow", enforceAuthOnNavigation);
    window.addEventListener("popstate", enforceAuthOnNavigation);
    window.addEventListener("storage", handleStorage);

    return () => {
      cancelled = true;
      window.removeEventListener("pageshow", enforceAuthOnNavigation);
      window.removeEventListener("popstate", enforceAuthOnNavigation);
      window.removeEventListener("storage", handleStorage);
    };
  }, [role, pathname, router]);

  // Multi-browser independent session renewal heartbeat (HttpOnly refresh cookie)
  useEffect(() => {
    const checkAndRenewSession = async () => {
      if (typeof window === "undefined") return;
      const token = getAccessToken();
      if (!token) return;

      try {
        const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
        const now = Date.now();
        // Renew when within 5 minutes of 15-min access token expiry
        if (payload?.exp && payload.exp * 1000 - now < 5 * 60 * 1000) {
          await refreshSessionToken();
        }
      } catch {
        // Ignore malformed token
      }
    };

    const interval = setInterval(checkAndRenewSession, 3 * 60 * 1000);
    const handleFocus = () => {
      checkAndRenewSession();
    };
    window.addEventListener("focus", handleFocus);
    document.addEventListener("visibilitychange", handleFocus);

    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", handleFocus);
      document.removeEventListener("visibilitychange", handleFocus);
    };
  }, []);

  if (!authorized) {
    return (
      <div className="min-h-screen bg-[#F8F9F7] dark:bg-[#0B1319] text-[#172B4D] dark:text-slate-100 flex items-center justify-center p-6 antialiased">
        <div className="bg-white dark:bg-[#111C24] border border-[#E5E9E6] dark:border-[#1E2E3B] rounded-2xl px-6 py-5 shadow-2xs flex items-center gap-3">
          <span className="w-4 h-4 rounded-full border-2 border-[#176B5B] dark:border-[#2DD4BF] border-t-transparent animate-spin" />
          <span className="text-xs font-semibold">Verifying authorized session...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F8F9F7] dark:bg-[#0B1319] text-[#172B4D] dark:text-slate-100 flex flex-col md:flex-row antialiased transition-colors">
      {/* Sidebar */}
      <Sidebar
        role={role}
        userName={userName}
        mobileOpen={mobileOpen}
        onMobileClose={() => setMobileOpen(false)}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          role={role}
          userName={userName}
          onMobileMenuOpen={() => setMobileOpen(true)}
          onOpenCommandPalette={() => setCommandOpen(true)}
          title={title}
        />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>

      {/* Ctrl+K Interactive Command Palette */}
      <CommandPalette
        role={role}
        isOpen={commandOpen}
        onClose={() => setCommandOpen(false)}
      />
    </div>
  );
}
