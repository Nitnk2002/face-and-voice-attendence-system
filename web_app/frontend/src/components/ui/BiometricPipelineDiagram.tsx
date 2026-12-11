"use client";

import React, { useState } from "react";
import { Pause, Play, ScanFace, ShieldCheck, Mic, Database, Cpu } from "lucide-react";

type LaneId = "face" | "pad" | "audit";

interface LaneSpec {
  id: LaneId;
  label: string;
  metric: string;
  detail: string;
  y: number;
  delay: string;
}

const LANES: LaneSpec[] = [
  {
    id: "face",
    label: "ArcFace 512-D Match",
    metric: "142 ms · Class-Scoped",
    detail: "Computes L2-normalized 512-D vector and matches only against students enrolled in the active course.",
    y: 64,
    delay: "0s",
  },
  {
    id: "pad",
    label: "MiniFASNet-V2 + Moiré FFT",
    metric: "Server-Enforced Gate",
    detail: "Screens every frame for flat-screen texture, LCD subpixel lattice, and glass specular glare before matching.",
    y: 160,
    delay: "0.42s",
  },
  {
    id: "audit",
    label: "16kHz Voice & SHA-256 Log",
    metric: "Realtime + Immutable",
    detail: "Supports 16kHz WAV check-in fallback, idempotent commits, and hash-chained PostgreSQL audit entries.",
    y: 256,
    delay: "0.84s",
  },
];

export function BiometricPipelineDiagram() {
  const [paused, setPaused] = useState(false);
  const [activeLane, setActiveLane] = useState<LaneId>("face");
  const [cycleKey, setCycleKey] = useState(0);

  const selected = LANES.find((l) => l.id === activeLane) || LANES[0];

  return (
    <div
      className={`relative rounded-2xl border border-[#D0D5DD] dark:border-slate-800 bg-white dark:bg-[#111921] p-6 sm:p-7 shadow-sm ak-gpu-stage ${
        paused ? "ak-paused" : ""
      }`}
      onMouseEnter={() => {
        if (!paused) setCycleKey((k) => k + 1);
      }}
    >
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#176B5B] dark:text-[#2DD4BF]">
            Live Verification Pipeline
          </span>
          <h3 className="text-lg sm:text-xl font-extrabold text-[#172B4D] dark:text-white tracking-tight">
            One capture. Three parallel server-side checks.
          </h3>
        </div>
        <button
          type="button"
          onClick={() => setPaused((p) => !p)}
          aria-label={paused ? "Resume pipeline animation" : "Pause pipeline animation"}
          title={paused ? "Resume animation" : "Pause animation"}
          className="w-8 h-8 rounded-full border border-[#D0D5DD] dark:border-slate-700 bg-[#F8F9F7] dark:bg-slate-900 text-[#172B4D] dark:text-slate-200 flex items-center justify-center ak-btn"
        >
          {paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
        </button>
      </div>

      {/* Interactive Parallel-Lanes SVG + Nodes */}
      <div className="grid lg:grid-cols-12 gap-6 items-center">
        <div className="lg:col-span-8 relative rounded-xl bg-[#0D1620] border border-slate-800 p-4 overflow-hidden">
          <svg
            key={cycleKey}
            viewBox="0 0 760 320"
            className="w-full h-auto block"
            role="img"
            aria-label="Parallel biometric verification lanes from kiosk input through FastAPI core to ArcFace, MiniFASNet-V2, and SHA-256 audit log"
          >
            {/* Subtle dot pattern */}
            <defs>
              <pattern id="ak-dg-dots" width="20" height="20" patternUnits="userSpaceOnUse">
                <circle cx="2" cy="2" r="1" fill="rgba(45,212,191,0.12)" />
              </pattern>
            </defs>
            <rect width="760" height="320" fill="url(#ak-dg-dots)" />

            {/* Input -> Core Hairline & Pulse */}
            <path d="M 152 160 L 266 160" stroke="rgba(148,163,184,0.35)" strokeWidth="2" fill="none" />
            <path
              d="M 152 160 L 266 160"
              stroke="#2DD4BF"
              strokeWidth="2.5"
              fill="none"
              className="ak-pulse-line"
            />

            {/* Core -> 3 Parallel Lanes */}
            {LANES.map((lane) => {
              const isSelected = lane.id === activeLane;
              const d =
                lane.y === 160
                  ? "M 414 160 L 520 160"
                  : `M 414 160 C 460 160, 464 ${lane.y}, 520 ${lane.y}`;
              return (
                <g key={lane.id}>
                  <path
                    d={d}
                    stroke={isSelected ? "rgba(45,212,191,0.65)" : "rgba(148,163,184,0.28)"}
                    strokeWidth={isSelected ? "2.4" : "1.8"}
                    fill="none"
                  />
                  <path
                    d={d}
                    stroke={lane.id === "pad" ? "#FB7185" : lane.id === "audit" ? "#38BDF8" : "#2DD4BF"}
                    strokeWidth="2.6"
                    fill="none"
                    className="ak-pulse-line"
                    style={{ animationDelay: lane.delay }}
                  />
                </g>
              );
            })}

            {/* Input Node */}
            <g transform="translate(18, 122)">
              <rect
                width="134"
                height="76"
                rx="12"
                fill="#111C24"
                stroke="rgba(148,163,184,0.4)"
                strokeWidth="1.5"
              />
              <text x="67" y="34" textAnchor="middle" fill="#F8FAFC" fontSize="13" fontWeight="700">
                Kiosk Input
              </text>
              <text x="67" y="54" textAnchor="middle" fill="#94A3B8" fontSize="10.5" fontFamily="monospace">
                JPEG · 16kHz WAV
              </text>
            </g>

            {/* Core Processor Node */}
            <g transform="translate(266, 114)">
              <rect
                width="148"
                height="92"
                rx="14"
                fill="#176B5B"
                stroke="#2DD4BF"
                strokeWidth="2"
              />
              <text x="74" y="42" textAnchor="middle" fill="#FFFFFF" fontSize="13.5" fontWeight="800">
                FastAPI Gate
              </text>
              <text x="74" y="62" textAnchor="middle" fill="#CCFBF1" fontSize="10.5" fontFamily="monospace">
                RBAC · Class Scope
              </text>
            </g>

            {/* 3 Clickable Destination Lane Nodes */}
            {LANES.map((lane) => {
              const isSelected = lane.id === activeLane;
              const strokeCol =
                lane.id === "pad"
                  ? isSelected
                    ? "#FB7185"
                    : "rgba(251,113,133,0.4)"
                  : lane.id === "audit"
                  ? isSelected
                    ? "#38BDF8"
                    : "rgba(56,189,248,0.4)"
                  : isSelected
                  ? "#2DD4BF"
                  : "rgba(45,212,191,0.4)";
              return (
                <g
                  key={lane.id}
                  transform={`translate(520, ${lane.y - 34})`}
                  className="cursor-pointer"
                  onClick={() => setActiveLane(lane.id)}
                  onMouseEnter={() => setActiveLane(lane.id)}
                >
                  <rect
                    width="222"
                    height="68"
                    rx="12"
                    fill={isSelected ? "#162634" : "#111C24"}
                    stroke={strokeCol}
                    strokeWidth={isSelected ? "2" : "1.4"}
                  />
                  <text x="16" y="29" fill="#F8FAFC" fontSize="12.5" fontWeight="700">
                    {lane.label}
                  </text>
                  <text x="16" y="49" fill="#94A3B8" fontSize="10.5" fontFamily="monospace">
                    {lane.metric}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        {/* Interactive Inspector Card for Selected Lane */}
        <div className="lg:col-span-4 space-y-3">
          <div className="p-4 rounded-xl bg-[#F8F9F7] dark:bg-[#0E161E] border border-[#E5E9E6] dark:border-slate-800">
            <div className="flex items-center gap-2 text-xs font-bold text-[#176B5B] dark:text-[#2DD4BF] mb-2">
              {selected.id === "face" ? (
                <ScanFace className="w-4 h-4" />
              ) : selected.id === "pad" ? (
                <ShieldCheck className="w-4 h-4" />
              ) : (
                <Database className="w-4 h-4" />
              )}
              <span>{selected.label}</span>
            </div>
            <p className="text-xs text-[#526077] dark:text-slate-300 leading-relaxed mb-3">
              {selected.detail}
            </p>
            <div className="text-[11px] font-mono text-[#172B4D] dark:text-slate-200 px-2.5 py-1.5 rounded-lg bg-white dark:bg-[#111921] border border-[#E5E9E6] dark:border-slate-800 inline-flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5 text-[#176B5B] dark:text-[#2DD4BF]" />
              <span>{selected.metric}</span>
            </div>
          </div>

          {/* Clickable Lane Switcher Buttons */}
          <div className="grid grid-cols-3 gap-1.5">
            {LANES.map((lane) => {
              const active = lane.id === activeLane;
              return (
                <button
                  key={lane.id}
                  type="button"
                  onClick={() => setActiveLane(lane.id)}
                  className={`py-2 px-2 rounded-lg text-[11px] font-bold ak-btn ${
                    active
                      ? "bg-[#172B4D] dark:bg-[#176B5B] text-white"
                      : "bg-[#EAECE9] dark:bg-slate-800 text-[#475569] dark:text-slate-300"
                  }`}
                >
                  {lane.id === "face" ? "ArcFace" : lane.id === "pad" ? "Anti-Spoof" : "Voice + Log"}
                </button>
              );
            })}
          </div>
          <div className="flex items-center gap-2 text-[11px] text-[#667085] dark:text-slate-400">
            <Mic className="w-3.5 h-3.5 shrink-0 text-[#176B5B] dark:text-[#2DD4BF]" />
            <span>Hover or click any lane to inspect its server stage.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
