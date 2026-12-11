"use client";

import React, { useEffect, useState } from "react";
import { History, CheckCircle2, Clock4, Filter } from "lucide-react";
import { authFetch } from "@/lib/api";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState } from "@/components/ui/EmptyState";
import { ThemedSelect } from "@/components/ui/ThemedSelect";

export default function StudentAttendancePage() {
  const [records, setRecords] = useState<any[]>([]);
  const [classes, setClasses] = useState<any[]>([]);
  const [selectedClass, setSelectedClass] = useState("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStudentAttendance();
  }, []);

  const fetchStudentAttendance = async () => {
    setLoading(true);
    try {
      const res = await authFetch("/api/v1/portal/student/attendance");
      if (!res.ok) return;
      const data = await res.json();
      setClasses(data.classes || []);
      setRecords(data.records || []);
    } catch {
      // Fallback
    } finally {
      setLoading(false);
    }
  };

  const filtered = records.filter(
    (r) => selectedClass === "all" || r.classId === selectedClass
  );

  return (
    <DashboardLayout role="student" title="My Attendance">
      <PageHeader
        title="My Attendance Records"
        description="Complete chronological log of all lecture check-ins verified by the system."
      />

      {/* Filter Row */}
      <div className="bg-white rounded-2xl border border-[#E5E9E6] p-4 mb-6 shadow-2xs flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="text-xs font-semibold text-[#667085]">Filter by course:</span>
          <ThemedSelect
            value={selectedClass}
            onChange={setSelectedClass}
            ariaLabel="Filter by course"
            variant="subtle"
            options={[
              { value: "all", label: "All Enrolled Courses" },
              ...classes.map((c) => ({ value: c.id, label: c.class_name })),
            ]}
            className="min-w-[180px]"
          />
        </div>

        <div className="text-xs text-[#667085]">
          Verified Check-Ins: <strong>{filtered.length}</strong>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-[#E5E9E6] p-6 shadow-2xs">
        {loading ? (
          <div className="py-12 text-center text-xs text-[#667085]">Loading attendance logs...</div>
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No Attendance Check-Ins Found"
            description="You have no recorded check-ins for the selected course filter."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8F9F7] text-[#667085] uppercase border-y border-[#E5E9E6] font-semibold">
                <tr>
                  <th className="px-4 py-3">Course Title</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Verification Method</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E9E6]">
                {filtered.map((item) => (
                  <tr key={item.id} className="hover:bg-[#F8F9F7]/50 transition-colors">
                    <td className="px-4 py-3.5 font-semibold text-[#172B4D]">
                      {item.className}
                    </td>
                    <td className="px-4 py-3.5 text-[#667085]">{item.date}</td>
                    <td className="px-4 py-3.5 capitalize text-[#667085]">
                      {item.method === "face"
                        ? "Facial Recognition (ArcFace)"
                        : item.method === "voice"
                        ? "Vocal Spectrogram"
                        : "Instructor Manual Verification"}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status="Present" size="sm" />
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono text-[#667085]">
                      {new Date(item.markedAt).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
