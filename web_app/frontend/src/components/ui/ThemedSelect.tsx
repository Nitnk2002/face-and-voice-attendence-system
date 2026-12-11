"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";

export interface ThemedSelectOption {
  value: string;
  label: string;
}

interface ThemedSelectProps {
  value: string;
  onChange: (value: string) => void;
  options: ThemedSelectOption[];
  placeholder?: string;
  ariaLabel?: string;
  variant?: "default" | "accent" | "subtle";
  size?: "sm" | "md";
  className?: string;
  disabled?: boolean;
}

export function ThemedSelect({
  value,
  onChange,
  options,
  placeholder = "Select an option",
  ariaLabel,
  variant = "default",
  size = "sm",
  className = "",
  disabled = false,
}: ThemedSelectProps) {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState<number>(-1);
  const rootRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  const selectedOption = options.find((o) => o.value === value);

  useEffect(() => {
    if (!open) return;
    const handlePointerDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  const toggleOpen = () => {
    if (disabled) return;
    setOpen((prev) => {
      const next = !prev;
      if (next) {
        const idx = options.findIndex((o) => o.value === value);
        setActiveIndex(idx >= 0 ? idx : 0);
      }
      return next;
    });
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return;
    if (!open && (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      toggleOpen();
      return;
    }
    if (!open) return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % Math.max(1, options.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev - 1 + options.length) % Math.max(1, options.length));
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      const chosen = options[activeIndex];
      if (chosen) {
        onChange(chosen.value);
        setOpen(false);
      }
    }
  };

  const triggerStyles =
    variant === "accent"
      ? "bg-white dark:bg-[#111C24] border-[#176B5B] dark:border-[#2DD4BF]/60 text-[#176B5B] dark:text-[#2DD4BF] font-bold hover:bg-[#F4F8F6] dark:hover:bg-[#172631]"
      : variant === "subtle"
      ? "bg-[#F8F9F7] dark:bg-[#172631] border-[#D0D5DD] dark:border-[#1E2E3B] text-[#172B4D] dark:text-slate-100 font-semibold hover:border-[#176B5B]/60 dark:hover:border-[#2DD4BF]/50"
      : "bg-white dark:bg-[#111C24] border-[#D0D5DD] dark:border-[#1E2E3B] text-[#172B4D] dark:text-slate-100 font-semibold hover:border-[#176B5B]/60 dark:hover:border-[#2DD4BF]/50";

  const sizeStyles = size === "md" ? "px-3.5 py-2.5 text-xs" : "px-3 py-2 text-xs";

  return (
    <div ref={rootRef} className={`relative inline-block ${className}`}>
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        aria-label={ariaLabel}
        onClick={toggleOpen}
        onKeyDown={handleKeyDown}
        className={`w-full flex items-center justify-between gap-2 rounded-xl border transition-colors focus:outline-none focus:border-[#176B5B] dark:focus:border-[#2DD4BF] focus:ring-1 focus:ring-[#176B5B]/30 dark:focus:ring-[#2DD4BF]/30 disabled:opacity-50 disabled:cursor-not-allowed ${sizeStyles} ${triggerStyles}`}
      >
        <span className="truncate text-left">
          {selectedOption ? selectedOption.label : placeholder}
        </span>
        <ChevronDown
          className={`w-3.5 h-3.5 shrink-0 opacity-75 transition-transform duration-150 ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <ul
          id={listId}
          role="listbox"
          className="absolute left-0 right-0 min-w-[200px] mt-1.5 z-50 max-h-60 overflow-y-auto rounded-xl border border-[#E5E9E6] dark:border-[#1E2E3B] bg-white dark:bg-[#111C24] py-1 shadow-lg shadow-slate-900/10 dark:shadow-black/50"
        >
          {options.length === 0 ? (
            <li className="px-3 py-2 text-xs text-[#667085] dark:text-slate-400">
              No options available
            </li>
          ) : (
            options.map((opt, idx) => {
              const isSelected = opt.value === value;
              const isActive = idx === activeIndex;
              return (
                <li
                  key={opt.value}
                  role="option"
                  aria-selected={isSelected}
                  onMouseEnter={() => setActiveIndex(idx)}
                  onClick={() => {
                    onChange(opt.value);
                    setOpen(false);
                  }}
                  className={`flex items-center justify-between gap-2 px-3 py-2 text-xs cursor-pointer transition-colors ${
                    isSelected
                      ? "bg-[#E7F3EF] dark:bg-[#2DD4BF]/15 text-[#176B5B] dark:text-[#2DD4BF] font-semibold"
                      : isActive
                      ? "bg-[#F4F6F4] dark:bg-[#172631] text-[#172B4D] dark:text-slate-100"
                      : "text-[#172B4D] dark:text-slate-200 hover:bg-[#F4F6F4] dark:hover:bg-[#172631]"
                  }`}
                >
                  <span className="truncate">{opt.label}</span>
                  {isSelected && <Check className="w-3.5 h-3.5 shrink-0" />}
                </li>
              );
            })
          )}
        </ul>
      )}
    </div>
  );
}
