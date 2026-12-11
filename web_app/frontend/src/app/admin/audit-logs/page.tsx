"use client";

import React, { useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { authFetch } from "@/lib/api";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { SearchInput } from "@/components/ui/SearchInput";
import { EmptyState } from "@/components/ui/EmptyState";

interface AuditEntry {
  id: string;
  seq: number;
  timestamp: string;
  actor: string;
  actor_role: string;
  action: string;
  resource: string;
  result: string;
  prev_hash: string;
  hash: string;
}

export default function AdminAuditLogsPage() {
  const [logs, setLogs] = useState<AuditEntry[]>([]);
  const [chainValid, setChainValid] = useState<boolean | null>(null);
  const [checkedCount, setCheckedCount] = useState<number>(0);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAuditStream();
  }, []);

  const fetchAuditStream = async () => {
    setLoading(true);
    try {
      const res = await authFetch("/api/v1/admin/audit-logs?limit=200");
      if (!res.ok) return;
      const data = await res.json();
      setLogs(data.logs || []);
      setChainValid(Boolean(data.chain_valid));
      setCheckedCount(Number(data.checked_count || 0));
    } catch {
      // Fallback
    } finally {
      setLoading(false);
    }
  };

  const filtered = logs.filter(
    (l) =>
      l.actor.toLowerCase().includes(search.toLowerCase()) ||
      l.action.toLowerCase().includes(search.toLowerCase()) ||
      l.resource.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <DashboardLayout role="admin" title="Audit Logs">
      <PageHeader
        title="Institutional Audit Logs"
        description="Append-only, cryptographically hash-chained ledger of biometric check-ins, enrollments, session state changes, and administrative actions."
        action={
          chainValid !== null ? (
            <div
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border text-xs font-bold ${
                chainValid
                  ? "bg-[#F4FBF7] border-[#CEEAD6] text-[#16845B]"
                  : "bg-[#FDF4F4] border-[#FAD2CF] text-[#C2413B]"
              }`}
            >
              {chainValid ? (
                <ShieldCheck className="w-4 h-4 shrink-0" />
              ) : (
                <ShieldAlert className="w-4 h-4 shrink-0" />
              )}
              <span>
                {chainValid
                  ? `SHA-256 Chain Verified (${checkedCount} entries)`
                  : "Chain Integrity Alert: Tampering Detected"}
              </span>
            </div>
          ) : undefined
        }
      />

      {/* Filter Row */}
      <div className="bg-white rounded-2xl border border-[#E5E9E6] p-4 mb-6 shadow-2xs flex flex-col sm:flex-row items-center justify-between gap-4">
        <SearchInput
          placeholder="Filter by actor, action, or target resource..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full sm:w-80"
        />
        <div className="text-xs text-[#667085]">
          Audit Events: <strong>{filtered.length}</strong>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-[#E5E9E6] p-6 shadow-2xs">
        {loading ? (
          <div className="py-12 text-center text-xs text-[#667085]">Verifying cryptographic audit chain...</div>
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No Audit Logs Recorded Yet"
            description="Administrative actions, enrollments, and attendance check-ins will appear here automatically."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-[#F8F9F7] text-[#667085] uppercase border-y border-[#E5E9E6] font-semibold font-sans">
                <tr>
                  <th className="px-4 py-3">Event ID</th>
                  <th className="px-4 py-3">Timestamp (UTC)</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Target Resource</th>
                  <th className="px-4 py-3">Result</th>
                  <th className="px-4 py-3 text-right">SHA-256 Chain Hash</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E9E6]">
                {filtered.map((log) => (
                  <tr key={log.id} className="hover:bg-[#F8F9F7]/50 transition-colors">
                    <td className="px-4 py-3.5 font-bold text-[#172B4D]">{log.id}</td>
                    <td className="px-4 py-3.5 text-[#667085]">
                      {log.timestamp ? new Date(log.timestamp).toISOString().replace("T", " ").slice(0, 19) : "—"}
                    </td>
                    <td className="px-4 py-3.5 text-[#172B4D]">
                      <div>{log.actor}</div>
                      <span className="text-[10px] text-[#8892A4] uppercase">{log.actor_role}</span>
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-[#176B5B]">{log.action}</td>
                    <td className="px-4 py-3.5 text-[#667085] truncate max-w-[200px]" title={log.resource}>
                      {log.resource}
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex px-2 py-0.5 rounded text-[10px] font-bold ${
                          log.result === "SUCCESS"
                            ? "bg-[#E6F4EA] text-[#137333]"
                            : "bg-[#FDF4F4] text-[#C2413B]"
                        }`}
                      >
                        {log.result}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-right text-[11px] text-[#667085]" title={log.hash}>
                      {log.hash.slice(0, 23)}…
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
