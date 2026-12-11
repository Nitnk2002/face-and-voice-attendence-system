"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, Info, X } from "lucide-react";

type ToastVariant = "success" | "warning" | "error" | "info";

interface ToastItem {
  id: string;
  title: string;
  description?: string;
  variant: ToastVariant;
}

interface ToastContextValue {
  toast: (title: string, variant?: ToastVariant, description?: string) => void;
}

const ToastContext = createContext<ToastContextValue>({
  toast: () => {},
});

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback(
    (title: string, variant: ToastVariant = "info", description?: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setItems((prev) => [...prev.slice(-3), { id, title, description, variant }]);
      setTimeout(() => dismiss(id), 4000);
    },
    [dismiss]
  );

  const variantClasses: Record<ToastVariant, string> = {
    success: "bg-[#F4FBF7] dark:bg-[#0F2920] border-[#CEEAD6] dark:border-[#1E523F] text-[#137333] dark:text-[#6EE7B7]",
    warning: "bg-[#FEFBF0] dark:bg-[#2A210D] border-[#FEEFC3] dark:border-[#5C4615] text-[#B06000] dark:text-[#FCD34D]",
    error: "bg-[#FDF4F4] dark:bg-[#2D1416] border-[#FAD2CF] dark:border-[#632429] text-[#C2413B] dark:text-[#FCA5A5]",
    info: "bg-white dark:bg-[#111C24] border-[#E5E9E6] dark:border-[#1E2E3B] text-[#172B4D] dark:text-[#E2E8F0]",
  };

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-[90] flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)] pointer-events-none"
      >
        {items.map((item) => (
          <div
            key={item.id}
            className={`pointer-events-auto animate-fade-up rounded-xl border p-3.5 shadow-lg backdrop-blur-md flex items-start gap-3 ${variantClasses[item.variant]}`}
          >
            {item.variant === "success" && <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />}
            {item.variant === "warning" && <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />}
            {item.variant === "error" && <XCircle className="w-4 h-4 shrink-0 mt-0.5" />}
            {item.variant === "info" && <Info className="w-4 h-4 shrink-0 mt-0.5" />}
            <div className="flex-1 min-w-0">
              <div className="text-xs font-bold leading-snug">{item.title}</div>
              {item.description && (
                <div className="text-[11px] opacity-85 mt-0.5 leading-relaxed">{item.description}</div>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className="p-0.5 rounded-md opacity-70 hover:opacity-100 transition-opacity"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
