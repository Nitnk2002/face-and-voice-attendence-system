"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Search,
  LayoutDashboard,
  ScanFace,
  Layers,
  CalendarCheck,
  Users,
  History,
  BarChart3,
  Settings,
  ShieldAlert,
  Building2,
  FileSpreadsheet,
  GraduationCap,
  UserCheck,
  Moon,
  Sun,
  LogOut,
  CornerDownLeft,
  X,
} from "lucide-react";
import { UserRole } from "./Sidebar";
import { useTheme } from "@/components/providers/ThemeProvider";
import { getLoginPathForRole, logoutSession } from "@/lib/api";

interface CommandItem {
  id: string;
  label: string;
  category: "Navigation" | "Actions";
  keywords: string;
  icon: React.ReactNode;
  onSelect: () => void;
}

interface CommandPaletteProps {
  role: UserRole;
  isOpen: boolean;
  onClose: () => void;
}

export function CommandPalette({ role, isOpen, onClose }: CommandPaletteProps) {
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);

  const items: CommandItem[] = useMemo(() => {
    const go = (href: string) => {
      onClose();
      router.push(href);
    };

    const roleNav: Record<UserRole, CommandItem[]> = {
      teacher: [
        { id: "t-dash", label: "Faculty Dashboard", category: "Navigation", keywords: "home overview", icon: <LayoutDashboard className="w-4 h-4" />, onSelect: () => go("/dashboard") },
        { id: "t-scan", label: "Launch Live Attendance Kiosk", category: "Navigation", keywords: "camera face voice scan", icon: <ScanFace className="w-4 h-4" />, onSelect: () => go("/dashboard/take-attendance") },
        { id: "t-cls", label: "My Classrooms", category: "Navigation", keywords: "courses sections", icon: <Layers className="w-4 h-4" />, onSelect: () => go("/dashboard/classes") },
        { id: "t-sess", label: "Attendance Sessions", category: "Navigation", keywords: "lectures open close", icon: <CalendarCheck className="w-4 h-4" />, onSelect: () => go("/dashboard/sessions") },
        { id: "t-stu", label: "Student Directory & Biometrics", category: "Navigation", keywords: "roster enrolled", icon: <Users className="w-4 h-4" />, onSelect: () => go("/dashboard/students") },
        { id: "t-att", label: "Attendance Logs & CSV Export", category: "Navigation", keywords: "history records", icon: <History className="w-4 h-4" />, onSelect: () => go("/dashboard/attendance") },
        { id: "t-rep", label: "Attendance Reports & Analytics", category: "Navigation", keywords: "charts eligibility", icon: <BarChart3 className="w-4 h-4" />, onSelect: () => go("/dashboard/reports") },
        { id: "t-set", label: "Faculty Settings", category: "Navigation", keywords: "password profile", icon: <Settings className="w-4 h-4" />, onSelect: () => go("/dashboard/settings") },
      ],
      admin: [
        { id: "a-dash", label: "Admin Executive Console", category: "Navigation", keywords: "overview home", icon: <LayoutDashboard className="w-4 h-4" />, onSelect: () => go("/admin/dashboard") },
        { id: "a-usr", label: "Campus User Directory", category: "Navigation", keywords: "teachers students accounts", icon: <Users className="w-4 h-4" />, onSelect: () => go("/admin/users") },
        { id: "a-cls", label: "Classroom Management", category: "Navigation", keywords: "assign faculty sections", icon: <Building2 className="w-4 h-4" />, onSelect: () => go("/admin/classes") },
        { id: "a-att", label: "System Attendance Records", category: "Navigation", keywords: "global csv", icon: <FileSpreadsheet className="w-4 h-4" />, onSelect: () => go("/admin/attendance") },
        { id: "a-aud", label: "Cryptographic Audit Logs", category: "Navigation", keywords: "sha256 security chain", icon: <ShieldAlert className="w-4 h-4" />, onSelect: () => go("/admin/audit-logs") },
        { id: "a-set", label: "System Settings", category: "Navigation", keywords: "thresholds retention", icon: <Settings className="w-4 h-4" />, onSelect: () => go("/admin/settings") },
      ],
      student: [
        { id: "s-dash", label: "Student Dashboard", category: "Navigation", keywords: "overview percentage", icon: <LayoutDashboard className="w-4 h-4" />, onSelect: () => go("/student/dashboard") },
        { id: "s-att", label: "My Attendance History", category: "Navigation", keywords: "records checkins", icon: <History className="w-4 h-4" />, onSelect: () => go("/student/attendance") },
        { id: "s-cls", label: "My Enrolled Courses", category: "Navigation", keywords: "classes join", icon: <GraduationCap className="w-4 h-4" />, onSelect: () => go("/student/classes") },
        { id: "s-pro", label: "My Profile & Security", category: "Navigation", keywords: "password privacy", icon: <UserCheck className="w-4 h-4" />, onSelect: () => go("/student/profile") },
      ],
    };

    const actions: CommandItem[] = [
      {
        id: "act-theme",
        label: theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode (Kiosk Glare-Free)",
        category: "Actions",
        keywords: "theme appearance dark light",
        icon: theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />,
        onSelect: () => {
          toggleTheme();
          onClose();
        },
      },
      {
        id: "act-logout",
        label: "Sign Out of This Browser",
        category: "Actions",
        keywords: "logout exit session",
        icon: <LogOut className="w-4 h-4" />,
        onSelect: async () => {
          onClose();
          await logoutSession();
          window.location.replace(getLoginPathForRole(role));
        },
      },
    ];

    return [...roleNav[role], ...actions];
  }, [role, theme, toggleTheme, router, onClose]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (i) => i.label.toLowerCase().includes(q) || i.keywords.toLowerCase().includes(q)
    );
  }, [items, query]);

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (cancelled) return;
      setQuery("");
      setSelectedIndex(0);
    });
    return () => {
      cancelled = true;
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex((prev) => (filtered.length > 0 ? (prev + 1) % filtered.length : 0));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex((prev) =>
          filtered.length > 0 ? (prev - 1 + filtered.length) % filtered.length : 0
        );
      } else if (e.key === "Enter" && filtered[selectedIndex]) {
        e.preventDefault();
        filtered[selectedIndex].onSelect();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, filtered, selectedIndex, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center pt-[12vh] px-4 bg-black/50 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg rounded-2xl bg-white dark:bg-[#111C24] border border-[#E5E9E6] dark:border-[#1E2E3B] shadow-2xl overflow-hidden animate-fade-up"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3.5 border-b border-[#E5E9E6] dark:border-[#1E2E3B]">
          <Search className="w-4 h-4 text-[#176B5B] dark:text-[#2DD4BF] shrink-0" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
            placeholder="Jump to a page or run an action..."
            className="flex-1 bg-transparent text-sm text-[#172B4D] dark:text-slate-100 placeholder:text-[#8892A4] focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close command palette"
            className="p-1 rounded-lg text-[#667085] hover:text-[#172B4D] dark:hover:text-white hover:bg-[#F4F6F4] dark:hover:bg-[#172631]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto p-2 space-y-1">
          {filtered.length === 0 ? (
            <div className="py-8 text-center text-xs text-[#667085] dark:text-slate-400">
              No matching pages or actions found.
            </div>
          ) : (
            filtered.map((item, idx) => {
              const active = idx === selectedIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setSelectedIndex(idx)}
                  onClick={item.onSelect}
                  className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left text-xs font-semibold transition-colors ${
                    active
                      ? "bg-[#E7F3EF] dark:bg-[#176B5B]/30 text-[#176B5B] dark:text-[#2DD4BF]"
                      : "text-[#172B4D] dark:text-slate-200 hover:bg-[#F8F9F7] dark:hover:bg-[#172631]"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <span className={active ? "text-[#176B5B] dark:text-[#2DD4BF]" : "text-[#667085] dark:text-slate-400"}>
                      {item.icon}
                    </span>
                    <span>{item.label}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-medium uppercase tracking-wider opacity-60">
                      {item.category}
                    </span>
                    {active && <CornerDownLeft className="w-3.5 h-3.5 opacity-80" />}
                  </div>
                </button>
              );
            })
          )}
        </div>

        <div className="px-4 py-2.5 border-t border-[#E5E9E6] dark:border-[#1E2E3B] bg-[#F8F9F7] dark:bg-[#0B1319] flex items-center justify-between text-[10px] text-[#667085] dark:text-slate-400">
          <span>Use ↑↓ to navigate · Enter to open</span>
          <span>ESC to close</span>
        </div>
      </div>
    </div>
  );
}
