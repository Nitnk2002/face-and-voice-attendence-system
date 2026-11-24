"use client";

import React from "react";
import Link from "next/link";
import { Menu, ScanFace, Search, Sun, Moon } from "lucide-react";
import { UserRole } from "./Sidebar";
import { useTheme } from "@/components/providers/ThemeProvider";

interface TopbarProps {
  role: UserRole;
  userName?: string;
  onMobileMenuOpen?: () => void;
  onOpenCommandPalette?: () => void;
  title?: string;
}

export function Topbar({
  role,
  userName = "User",
  onMobileMenuOpen,
  onOpenCommandPalette,
  title,
}: TopbarProps) {
  const { theme, toggleTheme } = useTheme();

  return (
    <header className="h-16 px-4 sm:px-6 bg-white/85 dark:bg-[#111C24]/85 backdrop-blur-md border-b border-[#E5E9E6] dark:border-[#1E2E3B] flex items-center justify-between sticky top-0 z-20 transition-colors">
      <div className="flex items-center gap-3 min-w-0">
        {onMobileMenuOpen && (
          <button
            type="button"
            onClick={onMobileMenuOpen}
            className="md:hidden p-2 rounded-xl text-[#526077] dark:text-slate-300 hover:text-[#172B4D] dark:hover:text-white hover:bg-[#F4F6F4] dark:hover:bg-[#172631] transition-colors"
            aria-label="Open Navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
        )}
        <div className="flex items-center gap-2.5 min-w-0">
          {title && (
            <span className="text-sm font-bold text-[#172B4D] dark:text-slate-100 truncate">
              {title}
            </span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {onOpenCommandPalette && (
          <button
            type="button"
            onClick={onOpenCommandPalette}
            className="hidden md:inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[#E5E9E6] dark:border-[#1E2E3B] bg-[#F8F9F7] dark:bg-[#0B1319] hover:border-[#176B5B]/50 dark:hover:border-[#2DD4BF]/50 text-xs text-[#526077] dark:text-slate-400 transition-all cursor-pointer"
          >
            <Search className="w-3.5 h-3.5" />
            <span>Quick jump...</span>
            <kbd className="ml-2 px-1.5 py-0.5 rounded bg-white dark:bg-[#172631] border border-[#D0D5DD] dark:border-[#2A3D4D] text-[10px] font-mono font-bold text-[#172B4D] dark:text-slate-200">
              Ctrl K
            </kbd>
          </button>
        )}

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          title={theme === "dark" ? "Light mode" : "Dark mode"}
          className="p-2 rounded-xl border border-[#E5E9E6] dark:border-[#1E2E3B] bg-white dark:bg-[#172631] text-[#526077] dark:text-amber-300 hover:text-[#172B4D] dark:hover:text-amber-200 hover:border-[#176B5B]/40 transition-all cursor-pointer"
        >
          {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        {role === "teacher" && (
          <Link
            href="/dashboard/take-attendance"
            className="hidden sm:inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#176B5B] hover:bg-[#12584A] text-white text-xs font-bold shadow-xs hover:shadow-sm transition-all"
          >
            <ScanFace className="w-3.5 h-3.5" />
            <span>Launch Kiosk</span>
          </Link>
        )}

        <div className="flex items-center gap-2.5 pl-3 border-l border-[#E5E9E6] dark:border-[#1E2E3B]">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#172B4D] to-[#176B5B] text-white flex items-center justify-center font-bold text-xs shadow-2xs">
            {userName.substring(0, 2).toUpperCase()}
          </div>
          <div className="hidden sm:block text-left">
            <div className="text-xs font-bold text-[#172B4D] dark:text-slate-100 leading-none">
              {userName}
            </div>
            <div className="text-[10px] text-[#526077] dark:text-slate-400 mt-0.5 capitalize">
              {role}
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
