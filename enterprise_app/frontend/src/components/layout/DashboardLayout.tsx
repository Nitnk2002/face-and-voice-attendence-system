"use client";

import React, { useState, useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import { Sidebar, UserRole } from "./Sidebar";
import { Topbar } from "./Topbar";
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
  const [userName, setUserName] = useState("Academic User");
  const [authorized, setAuthorized] = useState(false);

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
    return () => {
      cancelled = true;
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
      <div className="min-h-screen bg-[#F8F9F7] text-[#172B4D] flex items-center justify-center p-6 antialiased">
        <div className="bg-white border border-[#E5E9E6] rounded-2xl px-6 py-5 shadow-2xs flex items-center gap-3">
          <span className="w-4 h-4 rounded-full border-2 border-[#176B5B] border-t-transparent animate-spin" />
          <span className="text-xs font-semibold text-[#172B4D]">Verifying authorized session...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F8F9F7] text-[#172B4D] flex flex-col md:flex-row antialiased">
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
          title={title}
        />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
