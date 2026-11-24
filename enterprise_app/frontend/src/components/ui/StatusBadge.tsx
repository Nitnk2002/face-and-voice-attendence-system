import React from "react";

export type AttendanceStatus =
  | "Present"
  | "Absent"
  | "Pending"
  | "Flagged"
  | "Review"
  | "Verified"
  | "Active"
  | "Inactive"
  | "Completed";

interface StatusBadgeProps {
  status: AttendanceStatus | string;
  className?: string;
  size?: "sm" | "md";
}

export function StatusBadge({ status, className = "", size = "md" }: StatusBadgeProps) {
  const norm = (status || "").toLowerCase();

  let styles =
    "bg-[#F0F2F5] dark:bg-slate-800 text-[#475569] dark:text-slate-300 border-[#D0D5DD] dark:border-slate-700";
  let pulse = false;

  if (norm === "present" || norm === "verified" || norm === "active") {
    styles =
      "bg-[#E6F4EA] dark:bg-[#103226] text-[#137333] dark:text-[#34D399] border-[#CEEAD6] dark:border-[#1E523F]";
    pulse = norm === "active";
  } else if (norm === "absent" || norm === "inactive") {
    styles =
      "bg-[#FCE8E6] dark:bg-[#381619] text-[#C5221F] dark:text-[#F87171] border-[#FAD2CF] dark:border-[#632429]";
  } else if (norm === "pending") {
    styles =
      "bg-[#FEF7E0] dark:bg-[#33270E] text-[#B06000] dark:text-[#FBBF24] border-[#FEEFC3] dark:border-[#5C4615]";
  } else if (norm === "flagged" || norm === "review") {
    styles =
      "bg-[#FFF4E5] dark:bg-[#38210E] text-[#C05621] dark:text-[#FB923C] border-[#FBD38D] dark:border-[#6B3B14]";
  }

  const sizeClasses = size === "sm" ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-1 text-xs";

  return (
    <span
      className={`inline-flex items-center font-semibold rounded-full border transition-colors ${sizeClasses} ${styles} ${className}`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full bg-current mr-1.5 ${
          pulse ? "animate-pulse" : "opacity-80"
        }`}
      />
      {status}
    </span>
  );
}
