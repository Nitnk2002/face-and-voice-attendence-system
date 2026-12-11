"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, ExternalLink, RefreshCw } from "lucide-react";
import { BackendHealthStatus, checkBackendHealth, isLocalHostUrl } from "@/lib/api";

export function useBackendHealth() {
  const [healthStatus, setHealthStatus] = useState<BackendHealthStatus | null>(null);
  const [probingHealth, setProbingHealth] = useState(false);

  const runHealthCheck = useCallback(async () => {
    setProbingHealth(true);
    try {
      const res = await checkBackendHealth();
      setHealthStatus(res);
    } finally {
      setProbingHealth(false);
    }
  }, []);

  useEffect(() => {
    void runHealthCheck();
  }, [runHealthCheck]);

  useEffect(() => {
    if (!healthStatus || healthStatus.online) return;
    const timer = setInterval(() => {
      void runHealthCheck();
    }, 5000);
    return () => clearInterval(timer);
  }, [healthStatus, runHealthCheck]);

  return { healthStatus, probingHealth, runHealthCheck };
}

interface BackendStatusBannerProps {
  healthStatus: BackendHealthStatus | null;
  probingHealth: boolean;
  onRetry: () => void;
}

export function BackendStatusPill({
  healthStatus,
  probingHealth,
}: {
  healthStatus: BackendHealthStatus | null;
  probingHealth: boolean;
}) {
  if (healthStatus?.online) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-[#E8F5E9] dark:bg-emerald-950/60 text-[#2E7D32] dark:text-emerald-300 shrink-0 border border-[#C8E6C9] dark:border-emerald-800/60">
        <span className="w-1.5 h-1.5 rounded-full bg-[#2E7D32] dark:bg-emerald-400" />
        Online
      </span>
    );
  }
  if (probingHealth) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-[#F4F6F4] dark:bg-[#172631] text-[#667085] dark:text-slate-300 shrink-0 border border-[#E5E9E6] dark:border-[#1E2E3B]">
        <RefreshCw className="w-2.5 h-2.5 animate-spin" />
        Connecting
      </span>
    );
  }
  return null;
}

export function BackendStatusBanner({
  healthStatus,
  probingHealth,
  onRetry,
}: BackendStatusBannerProps) {
  if (!healthStatus || healthStatus.online) return null;

  const isLocal = isLocalHostUrl(healthStatus.url);

  return (
    <div className="mb-5 p-3 rounded-xl bg-[#FFF9E6] dark:bg-amber-950/35 border border-[#FFE7A3] dark:border-amber-700/50 text-xs text-[#8F6B00] dark:text-amber-200 flex flex-col gap-2">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-[#B28400] dark:text-amber-400" />
          <div>
            <span className="font-bold">
              {probingHealth ? "Waking up backend server..." : "Backend unreachable or waking up"}
            </span>
            <p className="text-[11px] text-[#7A5B00] dark:text-amber-300/90 mt-0.5">
              {isLocal
                ? `Retrying automatically (${healthStatus.error || "ensure FastAPI is running on port 8000"}).`
                : `Render free instances can take ~45s to wake up, or check CORS / NEXT_PUBLIC_API_URL (${healthStatus.error || "retrying automatically"}).`}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRetry}
          disabled={probingHealth}
          className="shrink-0 p-1 rounded-md hover:bg-[#FFF2BF] dark:hover:bg-amber-900/50 text-[#7A5B00] dark:text-amber-300 transition-colors"
          title="Retry connection"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${probingHealth ? "animate-spin" : ""}`} />
        </button>
      </div>
      <div className="flex items-center justify-between text-[11px] border-t border-[#FFE7A3]/60 dark:border-amber-800/50 pt-1.5">
        <span className="truncate max-w-[200px] text-[#9E7700] dark:text-amber-300/80 font-mono">
          {healthStatus.url}
        </span>
        <a
          href={healthStatus.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 font-semibold text-[#176B5B] dark:text-[#2DD4BF] hover:underline"
        >
          Wake up / Test <ExternalLink className="w-3 h-3" />
        </a>
      </div>
    </div>
  );
}
