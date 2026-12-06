import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { watchtowerApi } from "../api/endpoints";
import { MetricCard } from "../components/common/MetricCard";
import { StatusBadge } from "../components/common/StatusBadge";

const OUTCOME_COLORS = ["#15803D", "#B91C1C", "#FFE17C", "#A5AAA4"];

export function Overview() {
  const [range, setRange] = useState("24h");
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const summaryQ = useQuery({
    queryKey: ["dashboard-summary", range],
    queryFn: () => watchtowerApi.getDashboardSummary(range),
    refetchInterval: 10000,
  });

  const activityQ = useQuery({
    queryKey: ["dashboard-activity"],
    queryFn: () => watchtowerApi.getDashboardActivity(12),
    refetchInterval: 10000,
  });

  const demoMut = useMutation({
    mutationFn: watchtowerApi.runDemo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-activity"] });
      queryClient.invalidateQueries({ queryKey: ["audits"] });
    },
  });

  if (summaryQ.isLoading) return <div className="card">Loading overview metrics...</div>;
  if (summaryQ.isError) return <div className="card">Error loading summary: {String(summaryQ.error)}</div>;

  const s = summaryQ.data!;
  const outcomeData = [
    { name: "Verified", value: s.verified_calls },
    { name: "Violations", value: s.confirmed_violations },
    { name: "Disagreements", value: s.disagreements },
    { name: "Indeterminate", value: s.indeterminate_calls },
  ];
  const activityItems = activityQ.data?.items ?? [];
  const latencyChartData = activityItems.slice(0, 10).map((item) => ({
    call: item.call_id.slice(-10),
    ms: Number(item.execution_duration_ms.toFixed(3)),
  }));

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Overview Dashboard</h2>
          <p>{s.synthetic_data_label} — Real-time dual-engine audit telemetry</p>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <select value={range} onChange={(e) => setRange(e.target.value)}>
            <option value="1h">Last 1 Hour</option>
            <option value="24h">Last 24 Hours</option>
            <option value="7d">Last 7 Days</option>
          </select>
          <button className="btn" onClick={() => demoMut.mutate()} disabled={demoMut.isPending}>
            {demoMut.isPending ? "Running Demo..." : "Load Synthetic Demo"}
          </button>
        </div>
      </div>

      {s.calls_processed === 0 ? (
        <div className="notice">
          No audit runs recorded yet. Click <strong>Load Synthetic Demo</strong> to run all 9
          synthetic voice-agent scenarios through Engine A & Engine B.
        </div>
      ) : null}

      <div className="grid-cards">
        <MetricCard label="Total Calls Received" value={s.total_calls_received} />
        <MetricCard label="Calls Processed" value={s.calls_processed} />
        <MetricCard label="Verified Calls" value={s.verified_calls} />
        <MetricCard label="Confirmed Violations" value={s.confirmed_violations} />
        <MetricCard label="Disagreements" value={s.disagreements} />
        <MetricCard label="Indeterminate" value={s.indeterminate_calls} />
        <MetricCard label="Processing / Failed" value={`${s.calls_processing} / ${s.failed_attempts}`} />
        <MetricCard label="Avg Latency" value={`${s.avg_latency_ms} ms`} sub={`P95: ${s.p95_latency_ms} ms | P99: ${s.p99_latency_ms} ms`} />
        <MetricCard label="Throughput" value={`${s.calls_per_second} calls/s`} />
        <MetricCard label="Redis Queue Backlog" value={s.redis_queue_backlog} />
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Processing Outcomes</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={outcomeData} dataKey="value" nameKey="name" outerRadius={85} label>
                  {outcomeData.map((_, i) => (
                    <Cell key={i} fill={OUTCOME_COLORS[i % OUTCOME_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Recent Audit Latency (ms)</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={latencyChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#D9DDD5" />
                <XAxis dataKey="call" stroke="#555D57" fontSize={11} />
                <YAxis stroke="#555D57" fontSize={11} />
                <Tooltip />
                <Bar dataKey="ms" fill="#171E19" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Violations by Policy</h3>
          <div style={{ height: 220 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={s.violations_by_policy}>
                <CartesianGrid strokeDasharray="3 3" stroke="#D9DDD5" />
                <XAxis dataKey="policy_id" stroke="#555D57" fontSize={11} />
                <YAxis stroke="#555D57" fontSize={11} />
                <Tooltip />
                <Bar dataKey="count" fill="#B91C1C" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Engine Agreement vs Disagreement</h3>
          <div style={{ height: 220 }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={s.agreement_vs_disagreement} dataKey="value" nameKey="name" outerRadius={80} label>
                  <Cell fill="#171E19" />
                  <Cell fill="#FFE17C" />
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Recent Audit Activity</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Call ID</th>
                <th>Status</th>
                <th>Severity</th>
                <th>Violations</th>
                <th>Disagreements</th>
                <th>Duration (ms)</th>
              </tr>
            </thead>
            <tbody>
              {activityItems.map((row) => (
                <tr
                  key={row.run_id}
                  className="clickable"
                  onClick={() => navigate(`/calls/${encodeURIComponent(row.call_id)}`)}
                >
                  <td>{row.call_id}</td>
                  <td><StatusBadge status={row.final_status} /></td>
                  <td><StatusBadge status={row.overall_severity} /></td>
                  <td>{row.violations_count}</td>
                  <td>{row.disagreements_count}</td>
                  <td>{row.execution_duration_ms.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
