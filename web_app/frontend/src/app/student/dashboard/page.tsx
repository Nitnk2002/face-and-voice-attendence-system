"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  CalendarCheck,
  CheckCircle2,
  Clock4,
  GraduationCap,
  Layers,
  ArrowRight,
  TrendingUp,
  AlertCircle,
  Plus,
} from "lucide-react";
import { authFetch } from "@/lib/api";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatCard } from "@/components/ui/StatCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState } from "@/components/ui/EmptyState";

export default function StudentDashboard() {
  const [studentName, setStudentName] = useState("Student");
  const [studentId, setStudentId] = useState("");
  const [customId, setCustomId] = useState("");
  const [enrolledClasses, setEnrolledClasses] = useState<any[]>([]);
  const [attendanceRecords, setAttendanceRecords] = useState<any[]>([]);
  const [attendancePercentage, setAttendancePercentage] = useState(100);
  const [totalSessions, setTotalSessions] = useState(0);
  const [presentSessions, setPresentSessions] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStudentData();
  }, []);

  const fetchStudentData = async () => {
    setLoading(true);
    try {
      const res = await authFetch("/api/v1/portal/student/overview");
      if (!res.ok) return;
      const data = await res.json();
      if (data.profile) {
        setStudentId(data.profile.id);
        setStudentName(data.profile.name || "Student");
        setCustomId(data.profile.custom_id || "N/A");
      }
      setEnrolledClasses(data.enrolled_classes || []);
      setAttendanceRecords(data.attendance_records || []);
      setPresentSessions(data.present_sessions || 0);
      const total = data.total_sessions || 0;
      setTotalSessions(total);
      setAttendancePercentage(total > 0 ? data.attendance_percentage || 0 : 100);
    } catch {
      // Fallback
    } finally {
      setLoading(false);
    }
  };

  const isEligible = attendancePercentage >= 75;

  return (
    <DashboardLayout role="student" title="Student Hub">
      <PageHeader
        title={`Welcome, ${studentName}`}
        description={`Roll ID: ${customId} · Track your lecture attendance percentages and verification logs.`}
        action={
          <Link
            href="/join"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#176B5B] hover:bg-[#12584A] text-white text-xs font-bold shadow-xs transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Join New Class</span>
          </Link>
        }
      />

      {/* Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 mb-8">
        <StatCard
          label="Overall Attendance"
          value={`${attendancePercentage}%`}
          description={isEligible ? "Exam Eligible (≥75%)" : "Attendance Low (<75%)"}
          trend={{ value: `${attendancePercentage}%`, isPositive: isEligible }}
          variant={isEligible ? "success" : "error"}
        />
        <StatCard
          label="Present Lectures"
          value={presentSessions}
          description="Verified via face/voice"
          icon={<CheckCircle2 className="w-5 h-5" />}
        />
        <StatCard
          label="Total Conducted"
          value={totalSessions}
          description="Classroom sessions"
          icon={<CalendarCheck className="w-5 h-5" />}
        />
        <StatCard
          label="Enrolled Courses"
          value={enrolledClasses.length}
          description="Active class sections"
          icon={<GraduationCap className="w-5 h-5" />}
        />
      </div>

      <div className="grid lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Recent Check-in Logs (8 cols) */}
        <div className="lg:col-span-8 bg-white rounded-2xl border border-[#E5E9E6] p-6 shadow-2xs">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-base font-bold text-[#172B4D]">Recent Check-In Activity</h2>
              <p className="text-xs text-[#667085]">
                Your recent biometric and manual attendance check-ins.
              </p>
            </div>
            <Link
              href="/student/attendance"
              className="text-xs font-semibold text-[#176B5B] hover:underline flex items-center gap-1"
            >
              <span>Full History</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {loading ? (
            <div className="py-12 text-center text-xs text-[#667085]">Loading attendance...</div>
          ) : attendanceRecords.length === 0 ? (
            <EmptyState
              title="No Attendance Records Yet"
              description="When your instructor starts a lecture, check in via camera or voice to record your presence."
              actionText="View Enrolled Classes"
              actionHref="/student/classes"
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F8F9F7] text-[#667085] uppercase border-y border-[#E5E9E6] font-semibold">
                  <tr>
                    <th className="px-4 py-3">Course</th>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Method</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E9E6]">
                  {attendanceRecords.slice(0, 8).map((record) => {
                    const sess = record.attendance_sessions;
                    const cName = sess?.classes?.class_name || "Enrolled Course";
                    const dateStr = sess?.date || new Date(record.marked_at).toLocaleDateString();

                    return (
                      <tr key={record.id} className="hover:bg-[#F8F9F7]/50 transition-colors">
                        <td className="px-4 py-3.5 font-semibold text-[#172B4D]">{cName}</td>
                        <td className="px-4 py-3.5 text-[#667085]">{dateStr}</td>
                        <td className="px-4 py-3.5 capitalize text-[#667085]">
                          {record.method === "face"
                            ? "Face (ArcFace)"
                            : record.method === "voice"
                            ? "Voice Spectrogram"
                            : "Manual Verification"}
                        </td>
                        <td className="px-4 py-3.5">
                          <StatusBadge status="Present" size="sm" />
                        </td>
                        <td className="px-4 py-3.5 text-right font-mono text-[#667085]">
                          {new Date(record.marked_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right Column: Enrolled Courses & Biometric Card (4 cols) */}
        <div className="lg:col-span-4 space-y-6">
          <div className="bg-white rounded-2xl border border-[#E5E9E6] p-6 shadow-2xs">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#667085] mb-3">
              Enrolled Courses
            </h3>
            {enrolledClasses.length === 0 ? (
              <div className="py-4 text-center text-xs text-[#667085]">
                No classrooms enrolled. Join with a code from your teacher.
              </div>
            ) : (
              <div className="space-y-3">
                {enrolledClasses.map((cls) => (
                  <div
                    key={cls.id}
                    className="p-3.5 rounded-xl border border-[#E5E9E6] bg-[#F8F9F7]/60 flex items-center justify-between"
                  >
                    <div>
                      <div className="text-xs font-bold text-[#172B4D]">{cls.class_name}</div>
                      <div className="text-[10px] text-[#667085] font-mono">
                        Code: {cls.join_code}
                      </div>
                    </div>
                    <span className="text-[10px] font-bold text-[#16845B] bg-[#F4FBF7] border border-[#CEEAD6] px-2 py-0.5 rounded">
                      Enrolled
                    </span>
                  </div>
                ))}
              </div>
            )}
            <Link
              href="/join"
              className="mt-4 w-full py-2.5 rounded-xl border border-[#D0D5DD] bg-white hover:bg-[#F8F9F7] text-xs font-semibold text-[#172B4D] flex items-center justify-center gap-1.5 transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Join Another Course</span>
            </Link>
          </div>

          {/* Biometric Status Notice */}
          <div className="p-5 rounded-2xl bg-[#E7F3EF] border border-[#CEEAD6] text-xs text-[#176B5B] leading-relaxed">
            <strong className="block font-bold text-[#12584A] mb-1">
              Biometric Profile Active
            </strong>
            Your facial embeddings and voiceprint are stored as mathematical vectors. When attending
            class, you will be recognized in under 2 seconds.
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
