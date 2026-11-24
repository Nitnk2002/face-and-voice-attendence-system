import React from "react";

interface StatCardProps {
  label: string;
  value: string | number;
  description?: string;
  icon?: React.ReactNode;
  trend?: {
    value: string;
    isPositive?: boolean;
  };
  variant?: "default" | "success" | "warning" | "error";
}

export function StatCard({
  label,
  value,
  description,
  icon,
  trend,
  variant = "default",
}: StatCardProps) {
  const variantStyles = {
    default:
      "border-[#E5E9E6] dark:border-[#1E2E3B] bg-white dark:bg-[#111C24] hover:border-[#176B5B]/40 dark:hover:border-[#2DD4BF]/40",
    success:
      "border-[#CEEAD6] dark:border-[#1E523F] bg-gradient-to-br from-[#F4FBF7] to-white dark:from-[#0F2920] dark:to-[#111C24]",
    warning:
      "border-[#FEEFC3] dark:border-[#5C4615] bg-gradient-to-br from-[#FEFBF0] to-white dark:from-[#261E0D] dark:to-[#111C24]",
    error:
      "border-[#FAD2CF] dark:border-[#632429] bg-gradient-to-br from-[#FDF4F4] to-white dark:from-[#2A1416] dark:to-[#111C24]",
  };

  const iconBgStyles = {
    default: "bg-[#F4F6F4] dark:bg-[#172631] text-[#176B5B] dark:text-[#2DD4BF]",
    success: "bg-[#E6F4EA] dark:bg-[#163D2F] text-[#16845B] dark:text-[#34D399]",
    warning: "bg-[#FEF7E0] dark:bg-[#3B2E10] text-[#B7791F] dark:text-[#FBBF24]",
    error: "bg-[#FCE8E6] dark:bg-[#421B1F] text-[#C2413B] dark:text-[#F87171]",
  };

  const valueColors = {
    default: "text-[#172B4D] dark:text-slate-100",
    success: "text-[#16845B] dark:text-[#34D399]",
    warning: "text-[#B7791F] dark:text-[#FBBF24]",
    error: "text-[#C2413B] dark:text-[#F87171]",
  };

  return (
    <div
      className={`ak-interactive-card group p-5 rounded-2xl border ${variantStyles[variant]} shadow-2xs hover:shadow-md`}
    >
      <div className="flex items-center justify-between mb-3">
        <span className="text-[11px] font-bold text-[#526077] dark:text-slate-400 uppercase tracking-wider">
          {label}
        </span>
        {icon && (
          <div
            className={`w-9 h-9 rounded-xl flex items-center justify-center transition-transform duration-200 group-hover:scale-105 ${iconBgStyles[variant]}`}
          >
            {icon}
          </div>
        )}
      </div>
      <div className={`text-2xl sm:text-3xl font-extrabold ${valueColors[variant]} tracking-tight`}>
        {value}
      </div>
      {(description || trend) && (
        <div className="mt-2 flex items-center gap-2 text-xs text-[#526077] dark:text-slate-400">
          {trend && (
            <span
              className={`inline-flex items-center px-1.5 py-0.5 rounded-md text-[11px] font-bold ${
                trend.isPositive
                  ? "bg-[#E6F4EA] dark:bg-[#163D2F] text-[#16845B] dark:text-[#34D399]"
                  : "bg-[#FCE8E6] dark:bg-[#421B1F] text-[#C2413B] dark:text-[#F87171]"
              }`}
            >
              {trend.value}
            </span>
          )}
          {description && <span className="truncate">{description}</span>}
        </div>
      )}
    </div>
  );
}
