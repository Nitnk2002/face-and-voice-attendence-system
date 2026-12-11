"use client";

import { useEffect } from "react";
import { checkBackendHealth } from "@/lib/api";

/**
 * Silently pings /api/health when the user first lands on the site so a
 * sleeping Render free-tier backend starts waking up immediately in the background.
 */
export function BackendWarmup() {
  useEffect(() => {
    void checkBackendHealth();
  }, []);

  return null;
}
