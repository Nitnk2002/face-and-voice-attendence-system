"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ScanFace,
  Mic,
  ShieldCheck,
  CheckCircle2,
  Clock4,
  ArrowRight,
  Users,
  GraduationCap,
  Building2,
  AlertTriangle,
  Activity,
  Sparkles,
  Eye,
  UserCheck,
  ShieldAlert,
  Play,
  Pause,
  Radio,
  Smartphone,
  ShieldBan,
} from "lucide-react";
import { PublicNavbar } from "@/components/layout/PublicNavbar";
import { PublicFooter } from "@/components/layout/PublicFooter";
import { BiometricPipelineDiagram } from "@/components/ui/BiometricPipelineDiagram";

type SimMode = "face" | "voice" | "spoof";
type RoleTab = "teacher" | "student" | "admin";

interface SampleStudent {
  name: string;
  roll: string;
  faceScore: number;
  voiceScore: number;
  livenessScore: number;
  antiSpoof: string;
  status: "Verified" | "Review";
  time: string;
  avatar: string;
  phrase: string;
}

const SAMPLE_STUDENTS: SampleStudent[] = [
  {
    name: "Aarav Patel",
    roll: "CS21B042",
    faceScore: 98.4,
    voiceScore: 94.2,
    livenessScore: 99.1,
    antiSpoof: "Clean · MiniFASNet-V2 & Texture Normal",
    status: "Verified",
    time: "09:42:15 AM",
    avatar: "AP",
    phrase: "Present — Aarav Patel, CS21B042",
  },
  {
    name: "Priya Sharma",
    roll: "CS21B089",
    faceScore: 97.1,
    voiceScore: 92.8,
    livenessScore: 98.6,
    antiSpoof: "Clean · No Screen Bezel / Glare",
    status: "Verified",
    time: "09:42:38 AM",
    avatar: "PS",
    phrase: "Present — Priya Sharma, CS21B089",
  },
  {
    name: "Rohan Verma",
    roll: "CS21B104",
    faceScore: 95.6,
    voiceScore: 90.4,
    livenessScore: 97.4,
    antiSpoof: "Clean · RGB Subpixel Lattice Normal",
    status: "Verified",
    time: "09:43:02 AM",
    avatar: "RV",
    phrase: "Present — Rohan Verma, CS21B104",
  },
  {
    name: "Simran Kaur",
    roll: "CS21B112",
    faceScore: 78.2,
    voiceScore: 81.0,
    livenessScore: 54.0,
    antiSpoof: "Flagged · High Specular Reflection",
    status: "Review",
    time: "09:43:40 AM",
    avatar: "SK",
    phrase: "Present — Simran Kaur, CS21B112",
  },
];

const ROLE_SHOWCASE: Record<
  RoleTab,
  {
    badge: string;
    title: string;
    subtitle: string;
    primaryHref: string;
    primaryLabel: string;
    secondaryHref?: string;
    secondaryLabel?: string;
    highlights: { title: string; desc: string }[];
    workflow: string[];
  }
> = {
  teacher: {
    badge: "Faculty Suite",
    title: "Run live biometric sessions in seconds",
    subtitle:
      "Launch isolated classroom sessions, watch verified check-ins stream in real time, and retain full instructor override authority.",
    primaryHref: "/login",
    primaryLabel: "Open Teacher Portal",
    secondaryHref: "/how-it-works",
    secondaryLabel: "See Kiosk Flow",
    highlights: [
      {
        title: "One-Click Live Kiosk",
        desc: "Start a session and stream 512-D ArcFace + anti-spoofing checks directly from the classroom podium.",
      },
      {
        title: "Classroom Isolation",
        desc: "Every scan only matches against students enrolled in the active course — zero cross-class leakage.",
      },
      {
        title: "Audited Manual Overrides",
        desc: "Confirm borderline check-ins with one click, automatically recorded in the tamper-evident audit log.",
      },
    ],
    workflow: [
      "Create course & share 6-character join code",
      "Launch timestamped Live Attendance Session",
      "Monitor real-time face & voice check-ins",
      "Export clean CSV attendance ledgers",
    ],
  },
  student: {
    badge: "Student Self-Service",
    title: "Enroll once, check in effortlessly",
    subtitle:
      "Join courses with a single classroom code, capture your face & voiceprint with in-app playback checks, and track attendance live.",
    primaryHref: "/join",
    primaryLabel: "Join Class & Enroll",
    secondaryHref: "/student/login",
    secondaryLabel: "Student Sign In",
    highlights: [
      {
        title: "Centralized Biometric Profile",
        desc: "Register your 512-D face template and 16kHz voiceprint once and reuse it securely across enrolled courses.",
      },
      {
        title: "Live Audio Self-Check",
        desc: "Preview your recorded voice clip before submission to guarantee high acoustic verification quality.",
      },
      {
        title: "Transparent Attendance History",
        desc: "View per-course attendance percentages, session timestamps, and verification methods anytime.",
      },
    ],
    workflow: [
      "Sign up or sign in to Student Hub",
      "Enter classroom join code from instructor",
      "Complete guided face & voice enrollment",
      "Track real-time attendance & percentage alerts",
    ],
  },
  admin: {
    badge: "Institutional Oversight",
    title: "Campus-wide governance & cryptographic audits",
    subtitle:
      "Manage faculty accounts, department structures, biometric compliance, and hash-chained audit trails from one console.",
    primaryHref: "/admin/login",
    primaryLabel: "Open Admin Console",
    secondaryHref: "/security",
    secondaryLabel: "Security Architecture",
    highlights: [
      {
        title: "Strict Role-Based Access Control",
        desc: "Server-verified portal boundaries ensure students, teachers, and admins stay isolated in their own routes.",
      },
      {
        title: "Hash-Chained Audit Ledger",
        desc: "Every login, enrollment, and manual override is cryptographically linked to detect tampering.",
      },
      {
        title: "Institutional Reporting",
        desc: "Inspect cross-department attendance trends, active sessions, and export compliance-ready reports.",
      },
    ],
    workflow: [
      "Provision faculty accounts & classrooms",
      "Audit live sessions & biometric health",
      "Inspect tamper-evident security logs",
      "Export institution-wide attendance archives",
    ],
  },
};

export default function HomePage() {
  const [activeSimulatedStudent, setActiveSimulatedStudent] = useState(0);
  const [simMode, setSimMode] = useState<SimMode>("face");
  const [spoofAttackActive, setSpoofAttackActive] = useState(false);
  const [isScanningPulse, setIsScanningPulse] = useState(false);
  const [heroMotionPaused, setHeroMotionPaused] = useState(false);
  const [activeRoleTab, setActiveRoleTab] = useState<RoleTab>("teacher");

  const currentStudent = SAMPLE_STUDENTS[activeSimulatedStudent];
  const roleData = ROLE_SHOWCASE[activeRoleTab];

  const handleSelectStudent = (idx: number) => {
    setSpoofAttackActive(false);
    setActiveSimulatedStudent(idx);
    setIsScanningPulse(true);
    setTimeout(() => setIsScanningPulse(false), 650);
  };

  const handleToggleSpoofAttack = () => {
    setSpoofAttackActive((prev) => {
      const next = !prev;
      if (next) setSimMode("spoof");
      return next;
    });
  };

  const effectiveFaceScore = spoofAttackActive ? 41.8 : currentStudent.faceScore;
  const effectiveVoiceScore = spoofAttackActive ? 29.5 : currentStudent.voiceScore;
  const effectiveLiveness = spoofAttackActive ? 11.2 : currentStudent.livenessScore;
  const effectiveStatus = spoofAttackActive ? "Blocked" : currentStudent.status;

  return (
    <div className="min-h-screen bg-[#F8F9F7] dark:bg-[#0B1218] text-[#172B4D] dark:text-slate-100 selection:bg-[#176B5B]/20 selection:text-[#172B4D] dark:selection:text-white font-sans antialiased flex flex-col justify-between transition-colors">
      {/* SECTION 1: Shared Public Navigation */}
      <PublicNavbar />

      <main className="flex-1">
        {/* ========================================================================= */}
        {/* SECTION 2: Interactive Hero Section + Biometric Kiosk Playground */}
        {/* ========================================================================= */}
        <section className="relative ak-grid-bg border-b border-[#E5E9E6] dark:border-slate-800/80 overflow-hidden">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-10 pb-16 lg:py-20 relative z-10">
            <div className="grid lg:grid-cols-12 gap-12 lg:gap-8 items-center">
              {/* Left Column: Headline, Copy & CTAs */}
              <div className="lg:col-span-6 flex flex-col items-start text-left">
                {/* Eyebrow Label */}
                <div className="ak-hero-line inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#E7F3EF] dark:bg-[#176B5B]/25 text-[#176B5B] dark:text-[#2DD4BF] text-xs font-bold tracking-wider uppercase mb-5 border border-[#176B5B]/25 dark:border-[#2DD4BF]/30">
                  <span className="relative w-2 h-2 rounded-full bg-[#176B5B] dark:bg-[#2DD4BF] ak-live-dot" />
                  SMART ATTENDANCE · BUILT FOR EDUCATION
                </div>

                {/* Main Headline (Masked Line-by-Line Entrance, GPU Only) */}
                <h1 className="text-4xl sm:text-5xl lg:text-[54px] font-extrabold text-[#172B4D] dark:text-white tracking-tight leading-[1.12] mb-6">
                  <span className="ak-line-mask">
                    <span className="ak-hero-line">Attendance that knows</span>
                  </span>{" "}
                  <span className="ak-line-mask">
                    <span className="ak-hero-line-2">
                      it’s <span className="text-[#176B5B] dark:text-[#2DD4BF]">really you</span>.
                    </span>
                  </span>
                </h1>

                {/* Supporting Paragraph */}
                <p className="ak-hero-stagger-1 text-base sm:text-lg text-[#667085] dark:text-slate-400 leading-relaxed mb-8 max-w-xl">
                  Make classroom attendance faster, smarter, and more secure with 512-D facial
                  recognition, 16kHz voice verification, and multi-layer anti-spoofing defense.
                </p>

                {/* Primary & Secondary CTAs */}
                <div className="ak-hero-stagger-2 flex flex-wrap items-center gap-3.5 w-full sm:w-auto mb-8">
                  <Link
                    href="/login"
                    className="ak-btn w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-[#172B4D] dark:bg-[#176B5B] hover:bg-[#176B5B] dark:hover:bg-[#12584A] text-white text-sm font-semibold shadow-sm"
                  >
                    <span>Open Teacher Portal</span>
                    <ArrowRight className="w-4 h-4 ak-arrow" />
                  </Link>
                  <Link
                    href="/how-it-works"
                    className="ak-btn w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl border border-[#D0D5DD] dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-[#F2F4F2] dark:hover:bg-slate-800 text-[#172B4D] dark:text-slate-100 text-sm font-semibold shadow-2xs"
                  >
                    <span>See How It Works</span>
                  </Link>
                </div>

                {/* 3 Concise Trust Points */}
                <div className="ak-hero-stagger-3 grid grid-cols-1 sm:grid-cols-3 gap-3 pt-6 border-t border-[#E5E9E6] dark:border-slate-800 w-full text-xs font-medium text-[#475569] dark:text-slate-300">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-[#E7F3EF] dark:bg-[#176B5B]/25 text-[#176B5B] dark:text-[#2DD4BF] flex items-center justify-center shrink-0">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    </div>
                    <span>Face + voice verification</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-[#E7F3EF] dark:bg-[#176B5B]/25 text-[#176B5B] dark:text-[#2DD4BF] flex items-center justify-center shrink-0">
                      <ShieldCheck className="w-3.5 h-3.5" />
                    </div>
                    <span>Anti-spoofing defense</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-[#E7F3EF] dark:bg-[#176B5B]/25 text-[#176B5B] dark:text-[#2DD4BF] flex items-center justify-center shrink-0">
                      <Clock4 className="w-3.5 h-3.5" />
                    </div>
                    <span>Live classroom sync</span>
                  </div>
                </div>
              </div>

              {/* Right Column: Interactive Biometric Kiosk Playground */}
              <div className={`lg:col-span-6 ak-hero-settle ak-gpu-stage ${heroMotionPaused ? "ak-paused" : ""}`}>
                <div
                  className={`bg-white dark:bg-[#111921] rounded-2xl border shadow-xl overflow-hidden transition-colors duration-200 ${
                    spoofAttackActive
                      ? "border-[#E11D48] dark:border-rose-500 ring-2 ring-rose-500/20"
                      : "border-[#D0D5DD] dark:border-slate-800"
                  }`}
                >
                  {/* Console Chrome Bar */}
                  <div className="bg-[#172B4D] dark:bg-[#0D141C] px-4 py-3 flex items-center justify-between text-white border-b border-[#0F1E36] dark:border-slate-800">
                    <div className="flex items-center gap-2">
                      <div className="w-2.5 h-2.5 rounded-full bg-[#FF5F56]" />
                      <div className="w-2.5 h-2.5 rounded-full bg-[#FFBD2E]" />
                      <div className="w-2.5 h-2.5 rounded-full bg-[#27C93F]" />
                      <span className="ml-2 text-xs font-mono text-slate-300">
                        Apni Kaksha · Live Kiosk Console
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${
                          spoofAttackActive
                            ? "bg-rose-500/20 text-rose-300 border-rose-400/40"
                            : "bg-[#176B5B]/30 text-[#2DD4BF] border-[#2DD4BF]/30"
                        }`}
                      >
                        <span
                          className={`relative w-1.5 h-1.5 rounded-full ak-live-dot ${
                            spoofAttackActive ? "bg-rose-400" : "bg-[#2DD4BF]"
                          }`}
                        />
                        {spoofAttackActive ? "SPOOF ALERT" : "LIVE KIOSK"}
                      </span>
                      <button
                        type="button"
                        onClick={() => setHeroMotionPaused((p) => !p)}
                        aria-label={heroMotionPaused ? "Resume kiosk scan animation" : "Pause kiosk scan animation"}
                        title={heroMotionPaused ? "Resume animation" : "Pause animation"}
                        className="w-7 h-7 rounded-full bg-white/10 hover:bg-white/20 text-slate-200 flex items-center justify-center ak-btn"
                      >
                        {heroMotionPaused ? <Play className="w-3 h-3" /> : <Pause className="w-3 h-3" />}
                      </button>
                    </div>
                  </div>

                  {/* Interactive Mode Tabs + Spoof Test Button */}
                  <div className="px-4 py-3 bg-[#F8F9F7] dark:bg-[#0E161E] border-b border-[#E5E9E6] dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
                    <div className="inline-flex rounded-lg bg-[#EAECE9] dark:bg-slate-900 p-1 gap-1">
                      {(
                        [
                          { id: "face", label: "Face HUD", icon: ScanFace },
                          { id: "voice", label: "Voiceprint", icon: Mic },
                          { id: "spoof", label: "Anti-Spoof", icon: ShieldCheck },
                        ] as const
                      ).map((tab) => {
                        const Icon = tab.icon;
                        const active = simMode === tab.id;
                        return (
                          <button
                            key={tab.id}
                            type="button"
                            onClick={() => setSimMode(tab.id)}
                            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-semibold transition-all ${
                              active
                                ? "bg-white dark:bg-[#176B5B] text-[#172B4D] dark:text-white shadow-xs"
                                : "text-[#667085] dark:text-slate-400 hover:text-[#172B4D] dark:hover:text-slate-200"
                            }`}
                          >
                            <Icon className="w-3.5 h-3.5" />
                            <span>{tab.label}</span>
                          </button>
                        );
                      })}
                    </div>

                    <button
                      type="button"
                      onClick={handleToggleSpoofAttack}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition-all ${
                        spoofAttackActive
                          ? "bg-rose-600 text-white border-rose-600 shadow-xs"
                          : "bg-white dark:bg-slate-900 text-rose-700 dark:text-rose-400 border-rose-200 dark:border-rose-900/60 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                      }`}
                    >
                      {spoofAttackActive ? (
                        <>
                          <ShieldBan className="w-3.5 h-3.5" />
                          <span>Reset Spoof Test</span>
                        </>
                      ) : (
                        <>
                          <Smartphone className="w-3.5 h-3.5" />
                          <span>Simulate Phone Spoof</span>
                        </>
                      )}
                    </button>
                  </div>

                  {/* Interactive Biometric HUD Stage */}
                  <div className="p-5 space-y-4">
                    {/* Animated Scanner Viewport */}
                    <div
                      className={`relative rounded-xl overflow-hidden border p-4 transition-colors ${
                        spoofAttackActive
                          ? "bg-[#1D0F14] border-rose-500/50 text-rose-100"
                          : "bg-[#0D1924] border-slate-700/80 text-slate-100"
                      }`}
                    >
                      {/* Animated Laser Sweep Line */}
                      <div
                        className={`pointer-events-none absolute left-0 right-0 h-0.5 animate-scan-sweep ${
                          spoofAttackActive
                            ? "bg-gradient-to-r from-transparent via-rose-400 to-transparent shadow-[0_0_12px_#FB7185]"
                            : "bg-gradient-to-r from-transparent via-[#2DD4BF] to-transparent shadow-[0_0_12px_#2DD4BF]"
                        }`}
                      />

                      {/* HUD Corner Brackets */}
                      <span
                        className={`pointer-events-none absolute top-2.5 left-2.5 w-4 h-4 border-t-2 border-l-2 rounded-tl-xs ${
                          spoofAttackActive ? "border-rose-400" : "border-[#2DD4BF]"
                        }`}
                      />
                      <span
                        className={`pointer-events-none absolute top-2.5 right-2.5 w-4 h-4 border-t-2 border-r-2 rounded-tr-xs ${
                          spoofAttackActive ? "border-rose-400" : "border-[#2DD4BF]"
                        }`}
                      />
                      <span
                        className={`pointer-events-none absolute bottom-2.5 left-2.5 w-4 h-4 border-b-2 border-l-2 rounded-bl-xs ${
                          spoofAttackActive ? "border-rose-400" : "border-[#2DD4BF]"
                        }`}
                      />
                      <span
                        className={`pointer-events-none absolute bottom-2.5 right-2.5 w-4 h-4 border-b-2 border-r-2 rounded-br-xs ${
                          spoofAttackActive ? "border-rose-400" : "border-[#2DD4BF]"
                        }`}
                      />

                      <div className="flex items-center justify-between gap-4 relative z-10">
                        <div className="flex items-center gap-3">
                          <div
                            className={`w-12 h-12 rounded-xl flex items-center justify-center font-bold text-sm border transition-transform ${
                              isScanningPulse ? "scale-105" : "scale-100"
                            } ${
                              spoofAttackActive
                                ? "bg-rose-500/20 text-rose-200 border-rose-400/50"
                                : "bg-[#176B5B]/30 text-[#2DD4BF] border-[#2DD4BF]/40"
                            }`}
                          >
                            {currentStudent.avatar}
                          </div>
                          <div>
                            <div className="text-sm font-bold text-white flex items-center gap-2">
                              <span>{currentStudent.name}</span>
                              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/10 text-slate-300">
                                {currentStudent.roll}
                              </span>
                            </div>
                            <div className="text-[11px] font-mono text-slate-300 mt-0.5">
                              {simMode === "voice"
                                ? `“${currentStudent.phrase}”`
                                : spoofAttackActive
                                ? "Detected: Mobile LCD Glare + Moiré FFT Peak"
                                : `ArcFace 512-D · Logged at ${currentStudent.time}`}
                            </div>
                          </div>
                        </div>

                        <span
                          className={`text-[11px] font-bold px-2.5 py-1 rounded-full border shrink-0 ${
                            effectiveStatus === "Verified"
                              ? "bg-emerald-500/20 text-emerald-300 border-emerald-400/40"
                              : effectiveStatus === "Blocked"
                              ? "bg-rose-500/25 text-rose-200 border-rose-400/50"
                              : "bg-amber-500/20 text-amber-300 border-amber-400/40"
                          }`}
                        >
                          {effectiveStatus}
                        </span>
                      </div>

                      {/* Mode-Specific Live Visualizer */}
                      {simMode === "voice" ? (
                        <div className="mt-4 pt-3 border-t border-white/10 flex items-center justify-between gap-4">
                          <div className="flex items-end gap-1 h-7">
                            {[0, 120, 240, 80, 190, 310, 60, 160, 270, 110, 220, 40].map(
                              (delay, idx) => (
                                <span
                                  key={idx}
                                  style={{ animationDelay: `${delay}ms` }}
                                  className={`w-1 rounded-full animate-wave-bar ${
                                    spoofAttackActive ? "bg-rose-400" : "bg-[#2DD4BF]"
                                  }`}
                                />
                              )
                            )}
                          </div>
                          <span className="text-[11px] font-mono text-slate-300">
                            {spoofAttackActive
                              ? "Replay speaker distortion detected"
                              : "16kHz Mono WAV · Live vocal resonance"}
                          </span>
                        </div>
                      ) : simMode === "spoof" ? (
                        <div className="mt-4 pt-3 border-t border-white/10 grid grid-cols-3 gap-2 text-[11px] font-mono">
                          <div className="rounded-lg bg-white/5 px-2.5 py-1.5 border border-white/10">
                            <div className="text-slate-400 text-[10px]">MiniFASNet-V2</div>
                            <div
                              className={
                                spoofAttackActive
                                  ? "text-rose-300 font-bold"
                                  : "text-emerald-300 font-bold"
                              }
                            >
                              {spoofAttackActive ? "FAIL (0.11)" : `PASS (${(effectiveLiveness / 100).toFixed(2)})`}
                            </div>
                          </div>
                          <div className="rounded-lg bg-white/5 px-2.5 py-1.5 border border-white/10">
                            <div className="text-slate-400 text-[10px]">2D FFT Moiré</div>
                            <div
                              className={
                                spoofAttackActive
                                  ? "text-rose-300 font-bold"
                                  : "text-emerald-300 font-bold"
                              }
                            >
                              {spoofAttackActive ? "LCD Grid" : "Organic"}
                            </div>
                          </div>
                          <div className="rounded-lg bg-white/5 px-2.5 py-1.5 border border-white/10">
                            <div className="text-slate-400 text-[10px]">Specularity</div>
                            <div
                              className={
                                spoofAttackActive
                                  ? "text-rose-300 font-bold"
                                  : "text-emerald-300 font-bold"
                              }
                            >
                              {spoofAttackActive ? "Glass Glare" : "Normal"}
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="mt-4 pt-3 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-slate-300">
                          <span className="flex items-center gap-1.5">
                            <Radio
                              className={`w-3.5 h-3.5 ${
                                spoofAttackActive ? "text-rose-400" : "text-[#2DD4BF]"
                              } animate-pulse`}
                            />
                            <span>SCRFD Detector · 5-Point Alignment</span>
                          </span>
                          <span>Latency: 142ms</span>
                        </div>
                      )}
                    </div>

                    {/* 3 Live Telemetry Progress Bars */}
                    <div className="space-y-3 bg-[#F8F9F7] dark:bg-[#0E161E] rounded-xl p-4 border border-[#E5E9E6] dark:border-slate-800">
                      <div>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="font-medium text-[#475569] dark:text-slate-300 flex items-center gap-1.5">
                            <ScanFace className="w-3.5 h-3.5 text-[#176B5B] dark:text-[#2DD4BF]" />
                            Face Match (ArcFace 512-D)
                          </span>
                          <span className="font-mono font-bold text-[#172B4D] dark:text-white">
                            {effectiveFaceScore}%
                          </span>
                        </div>
                        <div className="w-full bg-[#E2E8F0] dark:bg-slate-800 h-1.5 rounded-full overflow-hidden">
                          <div
                            className={`w-full h-full rounded-full ak-meter-fill ${
                              effectiveFaceScore > 85
                                ? "bg-[#176B5B] dark:bg-[#2DD4BF]"
                                : effectiveFaceScore > 70
                                ? "bg-[#D97706]"
                                : "bg-rose-500"
                            }`}
                            style={{ transform: `scaleX(${effectiveFaceScore / 100})` }}
                          />
                        </div>
                      </div>

                      <div>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="font-medium text-[#475569] dark:text-slate-300 flex items-center gap-1.5">
                            <Mic className="w-3.5 h-3.5 text-[#176B5B] dark:text-[#2DD4BF]" />
                            Voiceprint (16kHz Acoustic)
                          </span>
                          <span className="font-mono font-bold text-[#172B4D] dark:text-white">
                            {effectiveVoiceScore}%
                          </span>
                        </div>
                        <div className="w-full bg-[#E2E8F0] dark:bg-slate-800 h-1.5 rounded-full overflow-hidden">
                          <div
                            className={`w-full h-full rounded-full ak-meter-fill ${
                              effectiveVoiceScore > 85
                                ? "bg-[#176B5B] dark:bg-[#2DD4BF]"
                                : effectiveVoiceScore > 70
                                ? "bg-[#D97706]"
                                : "bg-rose-500"
                            }`}
                            style={{ transform: `scaleX(${effectiveVoiceScore / 100})` }}
                          />
                        </div>
                      </div>

                      <div>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="font-medium text-[#475569] dark:text-slate-300 flex items-center gap-1.5">
                            <ShieldCheck className="w-3.5 h-3.5 text-[#176B5B] dark:text-[#2DD4BF]" />
                            Liveness & Anti-Spoof Confidence
                          </span>
                          <span className="font-mono font-bold text-[#172B4D] dark:text-white">
                            {effectiveLiveness}%
                          </span>
                        </div>
                        <div className="w-full bg-[#E2E8F0] dark:bg-slate-800 h-1.5 rounded-full overflow-hidden">
                          <div
                            className={`w-full h-full rounded-full ak-meter-fill ${
                              effectiveLiveness > 85
                                ? "bg-[#16845B] dark:bg-emerald-400"
                                : effectiveLiveness > 50
                                ? "bg-[#D97706]"
                                : "bg-rose-500"
                            }`}
                            style={{ transform: `scaleX(${effectiveLiveness / 100})` }}
                          />
                        </div>
                      </div>
                    </div>

                    {/* Interactive Student Switcher Pills */}
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <span className="text-[11px] font-medium text-[#667085] dark:text-slate-400 flex items-center gap-1.5">
                        <Activity className="w-3.5 h-3.5 text-[#176B5B] dark:text-[#2DD4BF]" />
                        <span>Inspect student check-in:</span>
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {SAMPLE_STUDENTS.map((s, idx) => (
                          <button
                            key={s.roll}
                            type="button"
                            onClick={() => handleSelectStudent(idx)}
                            className={`ak-btn px-2.5 py-1 rounded-lg text-[11px] font-semibold ${
                              activeSimulatedStudent === idx && !spoofAttackActive
                                ? "bg-[#172B4D] dark:bg-[#176B5B] text-white shadow-xs"
                                : "bg-[#EAECE9] dark:bg-slate-800 text-[#475569] dark:text-slate-300 hover:bg-[#DCDFD9] dark:hover:bg-slate-700"
                            }`}
                          >
                            {s.name.split(" ")[0]}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 3: Credibility Strip */}
        {/* ========================================================================= */}
        <section className="border-b border-[#E5E9E6] dark:border-slate-800 bg-white/80 dark:bg-[#111921]/80 py-6">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-6 items-center">
              {[
                {
                  icon: ScanFace,
                  title: "Face Recognition",
                  desc: "ArcFace 512-D Embeddings",
                },
                {
                  icon: Mic,
                  title: "Voice Verification",
                  desc: "16kHz Acoustic Spectrograms",
                },
                {
                  icon: ShieldCheck,
                  title: "Anti-Spoofing Checks",
                  desc: "Screen & Replay Detection",
                },
                {
                  icon: Clock4,
                  title: "Real-Time Attendance",
                  desc: "Sub-Second Verification",
                },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.title} className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-lg bg-[#E7F3EF] dark:bg-[#176B5B]/25 text-[#176B5B] dark:text-[#2DD4BF] flex items-center justify-center shrink-0 border border-[#CEEAD6] dark:border-[#2DD4BF]/20">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-[#172B4D] dark:text-slate-100 uppercase tracking-wider">
                        {item.title}
                      </div>
                      <div className="text-[11px] text-[#667085] dark:text-slate-400">
                        {item.desc}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 3B: Interactive Parallel-Lanes Biometric Pipeline Diagram */}
        {/* ========================================================================= */}
        <section className="py-16 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <BiometricPipelineDiagram />
        </section>

        {/* ========================================================================= */}
        {/* SECTION 4: The Problem and the Solution */}
        {/* ========================================================================= */}
        <section className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl mb-14">
            <span className="text-xs font-bold tracking-widest uppercase text-[#176B5B] dark:text-[#2DD4BF]">
              Reclaiming Educational Time
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-[#172B4D] dark:text-white tracking-tight mt-2 mb-4">
              Less time taking attendance. More time teaching.
            </h2>
            <p className="text-base sm:text-lg text-[#667085] dark:text-slate-400 leading-relaxed">
              Every day in colleges and schools, educators lose 10 to 15 minutes of instructional time
              calling out names while proxies compromise grading integrity. Apni Kaksha replaces
              paper registers with automated verification.
            </p>
          </div>

          <div className="grid lg:grid-cols-12 gap-8 items-stretch">
            {/* The 3 Everyday Problems */}
            <div className="lg:col-span-6 space-y-4">
              <div className="text-xs font-bold uppercase tracking-wider text-[#667085] dark:text-slate-400 px-1">
                The Friction of Traditional Roll Calls
              </div>

              {[
                {
                  num: "01",
                  title: "Manual roll calls interrupt lesson flow",
                  desc: "Calling out 60 to 100 names wastes 15–20% of an instruction hour. Teachers start late, lose student engagement, and scramble to complete syllabi.",
                },
                {
                  num: "02",
                  title: "Proxy attendance undermines academic integrity",
                  desc: "Paper signatures and simple shared QR codes are easily passed between peers, creating false attendance records and unearned credits.",
                },
                {
                  num: "03",
                  title: "Paper registers make reporting cumbersome",
                  desc: "Manual transcription into institutional spreadsheets is slow and error-prone. Department chairs receive attendance audits weeks behind schedule.",
                },
              ].map((problem) => (
                <div
                  key={problem.num}
                  className="p-5 rounded-xl border border-[#E5E9E6] dark:border-slate-800 bg-white dark:bg-[#111921] shadow-2xs ak-interactive-card"
                >
                  <div className="flex items-start gap-3.5">
                    <span className="font-mono text-sm font-bold text-[#B7791F] dark:text-amber-300 bg-[#FEF7E0] dark:bg-amber-950/50 w-7 h-7 rounded-lg flex items-center justify-center shrink-0">
                      {problem.num}
                    </span>
                    <div>
                      <h3 className="text-sm font-bold text-[#172B4D] dark:text-white mb-1">
                        {problem.title}
                      </h3>
                      <p className="text-xs text-[#667085] dark:text-slate-400 leading-relaxed">
                        {problem.desc}
                      </p>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* The Solution */}
            <div className="lg:col-span-6 bg-[#172B4D] dark:bg-[#0F1E2E] text-white p-7 rounded-2xl flex flex-col justify-between shadow-md border border-slate-800">
              <div>
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#176B5B]/30 text-[#2DD4BF] text-xs font-semibold mb-4 border border-[#2DD4BF]/25">
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>The Modernized Solution</span>
                </div>
                <h3 className="text-2xl font-bold mb-3 tracking-tight">
                  Session-based, multi-modal verification in seconds.
                </h3>
                <p className="text-slate-300 text-sm leading-relaxed mb-6">
                  Apni Kaksha creates isolated, timestamped attendance sessions where physical
                  presence is verified through biometric consensus rather than honor codes.
                </p>

                <div className="space-y-3.5 pt-2">
                  <div className="flex items-center gap-3">
                    <div className="w-6 h-6 rounded-full bg-[#176B5B] text-white flex items-center justify-center text-xs shrink-0 font-bold">
                      ✓
                    </div>
                    <span className="text-xs text-slate-200">
                      <strong>Instant Roll Closure:</strong> Teacher opens session, camera checks
                      attendees in under 3 seconds per student.
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="w-6 h-6 rounded-full bg-[#176B5B] text-white flex items-center justify-center text-xs shrink-0 font-bold">
                      ✓
                    </div>
                    <span className="text-xs text-slate-200">
                      <strong>Dual Biometric Assurance:</strong> Requires facial cosine match plus
                      acoustic vocal feature resonance.
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="w-6 h-6 rounded-full bg-[#176B5B] text-white flex items-center justify-center text-xs shrink-0 font-bold">
                      ✓
                    </div>
                    <span className="text-xs text-slate-200">
                      <strong>Automated Institutional Records:</strong> Sessions sync directly to
                      administrative logs with hash-chained audit trails.
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-8 pt-5 border-t border-slate-700/60 flex items-center justify-between text-xs text-slate-400">
                <span>Zero paper registers</span>
                <span>Cryptographic audit trail</span>
                <span>Immediate sync</span>
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 5: Security and Anti-Spoofing (#142820 Dark Security) */}
        {/* ========================================================================= */}
        <section id="security" className="py-20 bg-[#142820] text-slate-200 relative overflow-hidden">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
            <div className="max-w-3xl mb-14">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#176B5B]/30 text-[#2DD4BF] text-xs font-bold tracking-widest uppercase mb-4 border border-[#2DD4BF]/25">
                <ShieldAlert className="w-3.5 h-3.5" />
                DEFENSE-IN-DEPTH ARCHITECTURE
              </div>
              <h2 className="text-3xl sm:text-5xl font-extrabold tracking-tight mb-4 text-white">
                Built to question what the camera sees.
              </h2>
              <p className="text-base sm:text-lg text-slate-300 leading-relaxed">
                Attendance verification goes beyond recognizing a face. Apni Kaksha combines
                biometric matching with presentation-attack detection signals to identify
                suspicious check-ins, phone screens, and replay recordings.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-12">
              {[
                {
                  icon: Eye,
                  title: "Visual Presentation-Attack Signals",
                  desc: "Evaluates subpixel RGB grid variance, high-frequency 2D FFT Moiré patterns, screen glass specular glare, and bezel contours.",
                },
                {
                  icon: ScanFace,
                  title: "Facial ArcFace Matching",
                  desc: "Computes 512-dimensional normalized deep feature vectors using InsightFace ArcFace evaluated by cosine similarity thresholds.",
                },
                {
                  icon: Mic,
                  title: "Voice Feature Verification",
                  desc: "Extracts 16kHz acoustic spectral properties and pitch consistency from spoken prompts to catch loudspeaker replay distortion.",
                },
                {
                  icon: UserCheck,
                  title: "Verification Human Review",
                  desc: "Avoids treating matches as infallible. Borderline scores or anomalous signals trigger an immediate warning flag for instructor review.",
                },
              ].map((card) => {
                const Icon = card.icon;
                return (
                  <div
                    key={card.title}
                    className="bg-[#1C362B] border border-emerald-900/60 rounded-xl p-5 hover:border-[#2DD4BF]/60 hover:-translate-y-1 transition-all"
                  >
                    <div className="w-9 h-9 rounded-lg bg-[#176B5B]/30 text-[#2DD4BF] flex items-center justify-center mb-4">
                      <Icon className="w-4 h-4" />
                    </div>
                    <h3 className="text-sm font-bold text-white mb-2">{card.title}</h3>
                    <p className="text-xs text-slate-300 leading-relaxed">{card.desc}</p>
                  </div>
                );
              })}
            </div>

            <div className="p-4 rounded-xl bg-[#0E1B15] border border-emerald-900/80 text-xs text-slate-300 leading-relaxed flex items-start gap-3">
              <AlertTriangle className="w-4 h-4 text-[#EAB308] shrink-0 mt-0.5" />
              <div>
                <strong className="text-white">Technical Integrity Note:</strong> Biometric
                matching and anti-spoofing are deployed as multi-layer statistical detection
                signals, not infallible guarantees. Apni Kaksha empowers human educators with final
                review authority rather than relying on uncertified black-box claims.
              </div>
            </div>
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 6: Interactive Role Switcher Showcase */}
        {/* ========================================================================= */}
        <section className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <span className="text-xs font-bold tracking-widest uppercase text-[#176B5B] dark:text-[#2DD4BF]">
              Tailored Portals
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-[#172B4D] dark:text-white tracking-tight mt-2 mb-3">
              Purpose-built for every campus stakeholder
            </h2>
            <p className="text-sm text-[#667085] dark:text-slate-400">
              Switch roles below to explore each workspace, then jump directly into its portal.
            </p>
          </div>

          {/* Role Switcher Tabs */}
          <div className="flex justify-center mb-8">
            <div className="inline-flex flex-wrap justify-center gap-2 p-1.5 rounded-2xl bg-[#EAECE9] dark:bg-slate-900 border border-[#E5E9E6] dark:border-slate-800">
              {(
                [
                  { id: "teacher", label: "For Teachers", icon: GraduationCap },
                  { id: "student", label: "For Students", icon: Users },
                  { id: "admin", label: "For Administrators", icon: Building2 },
                ] as const
              ).map((tab) => {
                const Icon = tab.icon;
                const isActive = activeRoleTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveRoleTab(tab.id)}
                    className={`inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-bold transition-all ${
                      isActive
                        ? "bg-[#172B4D] dark:bg-[#176B5B] text-white shadow-sm"
                        : "text-[#475569] dark:text-slate-400 hover:text-[#172B4D] dark:hover:text-white"
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Interactive Role Preview Panel */}
          <div className="rounded-2xl border border-[#D0D5DD] dark:border-slate-800 bg-white dark:bg-[#111921] p-6 sm:p-8 shadow-sm mb-10">
            <div className="grid lg:grid-cols-12 gap-8 items-start">
              <div className="lg:col-span-7 space-y-6">
                <div>
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-[#E7F3EF] dark:bg-[#176B5B]/25 text-[#176B5B] dark:text-[#2DD4BF] mb-3">
                    {roleData.badge}
                  </span>
                  <h3 className="text-2xl font-extrabold text-[#172B4D] dark:text-white tracking-tight mb-2">
                    {roleData.title}
                  </h3>
                  <p className="text-sm text-[#667085] dark:text-slate-400 leading-relaxed">
                    {roleData.subtitle}
                  </p>
                </div>

                <div className="grid sm:grid-cols-3 gap-4">
                  {roleData.highlights.map((h) => (
                    <div
                      key={h.title}
                      className="p-4 rounded-xl bg-[#F8F9F7] dark:bg-[#0E161E] border border-[#E5E9E6] dark:border-slate-800"
                    >
                      <h4 className="text-xs font-bold text-[#172B4D] dark:text-white mb-1.5">
                        {h.title}
                      </h4>
                      <p className="text-[11px] text-[#667085] dark:text-slate-400 leading-relaxed">
                        {h.desc}
                      </p>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <Link
                    href={roleData.primaryHref}
                    className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-[#176B5B] hover:bg-[#12584A] text-white text-xs font-bold transition-all shadow-xs"
                  >
                    <span>{roleData.primaryLabel}</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                  {roleData.secondaryHref && roleData.secondaryLabel && (
                    <Link
                      href={roleData.secondaryHref}
                      className="inline-flex items-center gap-2 px-5 py-3 rounded-xl border border-[#D0D5DD] dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-[#F8F9F7] dark:hover:bg-slate-800 text-[#172B4D] dark:text-slate-200 text-xs font-bold transition-all"
                    >
                      <span>{roleData.secondaryLabel}</span>
                    </Link>
                  )}
                </div>
              </div>

              {/* Right Workflow Stepper */}
              <div className="lg:col-span-5 bg-[#F8F9F7] dark:bg-[#0E161E] rounded-xl border border-[#E5E9E6] dark:border-slate-800 p-5">
                <div className="flex items-center justify-between mb-4">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#172B4D] dark:text-slate-200 flex items-center gap-1.5">
                    <Play className="w-3.5 h-3.5 text-[#176B5B] dark:text-[#2DD4BF]" />
                    <span>Typical Workflow</span>
                  </span>
                  <span className="text-[10px] font-mono text-[#667085] dark:text-slate-400">
                    4 Steps
                  </span>
                </div>
                <ol className="space-y-3">
                  {roleData.workflow.map((step, idx) => (
                    <li
                      key={step}
                      className="flex items-start gap-3 p-3 rounded-lg bg-white dark:bg-[#111921] border border-[#E5E9E6] dark:border-slate-800"
                    >
                      <span className="w-6 h-6 rounded-full bg-[#E7F3EF] dark:bg-[#176B5B]/30 text-[#176B5B] dark:text-[#2DD4BF] font-mono text-xs font-bold flex items-center justify-center shrink-0">
                        {idx + 1}
                      </span>
                      <span className="text-xs font-medium text-[#172B4D] dark:text-slate-200 leading-snug pt-0.5">
                        {step}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </div>

          {/* Quick 1-Click Portal Access Row */}
          <div className="grid sm:grid-cols-3 gap-4">
            <Link
              href="/login"
              className="group p-4 rounded-xl border border-[#E5E9E6] dark:border-slate-800 bg-white dark:bg-[#111921] flex items-center justify-between ak-interactive-card"
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-[#172B4D] text-white flex items-center justify-center">
                  <GraduationCap className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-[#172B4D] dark:text-white">
                    Teacher Login
                  </div>
                  <div className="text-[11px] text-[#667085] dark:text-slate-400">
                    Classes & live kiosks
                  </div>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-[#667085] group-hover:text-[#176B5B] dark:group-hover:text-[#2DD4BF] group-hover:translate-x-0.5 transition-all" />
            </Link>

            <Link
              href="/join"
              className="group p-4 rounded-xl border border-[#176B5B]/40 bg-[#F4FBF7] dark:bg-[#176B5B]/15 flex items-center justify-between ak-interactive-card"
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-[#176B5B] text-white flex items-center justify-center">
                  <Users className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-[#172B4D] dark:text-white">
                    Student Enrollment
                  </div>
                  <div className="text-[11px] text-[#667085] dark:text-slate-400">
                    Join with classroom code
                  </div>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-[#176B5B] dark:text-[#2DD4BF] group-hover:translate-x-0.5 transition-all" />
            </Link>

            <Link
              href="/admin/login"
              className="group p-4 rounded-xl border border-[#E5E9E6] dark:border-slate-800 bg-white dark:bg-[#111921] flex items-center justify-between ak-interactive-card"
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-slate-100 dark:bg-slate-800 text-[#172B4D] dark:text-slate-200 flex items-center justify-center">
                  <Building2 className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-[#172B4D] dark:text-white">
                    Admin Console
                  </div>
                  <div className="text-[11px] text-[#667085] dark:text-slate-400">
                    Governance & audit logs
                  </div>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-[#667085] group-hover:text-[#176B5B] dark:group-hover:text-[#2DD4BF] group-hover:translate-x-0.5 transition-all" />
            </Link>
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 7: Final CTA */}
        {/* ========================================================================= */}
        <section className="py-20 bg-[#172B4D] dark:bg-[#0D141C] text-white border-t border-slate-800">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#176B5B]/30 text-[#2DD4BF] text-xs font-bold tracking-widest uppercase mb-6 border border-[#2DD4BF]/25">
              MODERNIZE YOUR CLASSROOM
            </div>
            <h2 className="text-3xl sm:text-5xl font-extrabold tracking-tight mb-5">
              Make every classroom check-in count.
            </h2>
            <p className="text-base sm:text-lg text-slate-300 max-w-2xl mx-auto mb-10 leading-relaxed">
              Streamline attendance, safeguard academic integrity, and give educators back valuable
              teaching hours.
            </p>

            <div className="flex flex-wrap items-center justify-center gap-4">
              <Link
                href="/login"
                className="inline-flex items-center gap-2 px-7 py-3.5 rounded-xl bg-[#176B5B] hover:bg-[#12584A] text-white text-sm font-bold transition-all shadow-md"
              >
                <span>Access Teacher Portal</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/join"
                className="inline-flex items-center gap-2 px-7 py-3.5 rounded-xl bg-white/10 hover:bg-white/15 text-white border border-white/20 text-sm font-bold transition-all"
              >
                <span>Student Enrollment</span>
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* SECTION 8: Shared Public Footer */}
      <PublicFooter />
    </div>
  );
}
