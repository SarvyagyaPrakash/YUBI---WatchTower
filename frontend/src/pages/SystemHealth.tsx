import { useQuery } from "@tanstack/react-query";
import { watchtowerApi } from "../api/endpoints";
import { MetricCard } from "../components/common/MetricCard";
import { StatusBadge } from "../components/common/StatusBadge";

export function SystemHealth() {
  const q = useQuery({
    queryKey: ["system-health"],
    queryFn: watchtowerApi.getSystemHealth,
    refetchInterval: 5000,
  });

  if (q.isLoading) return <div className="card">Checking infrastructure health...</div>;
  if (q.isError) return <div className="card">Error loading system health.</div>;

  const h = q.data!;
  return (
    <div>
      <div className="page-header">
        <div>
          <h2>System Health</h2>
          <p>Live PostgreSQL, Redis Streams, Dead-Letter Queue, and worker status.</p>
        </div>
        <StatusBadge status={h.status} />
      </div>

      <div className="grid-cards">
        <MetricCard label="Database" value={h.database.connected ? "Connected" : "Down"} sub={`Backend: ${h.database.backend ?? "unknown"}`} />
        <MetricCard label="Redis" value={h.redis.connected ? "Connected" : "Fallback"} sub={`Mode: ${h.redis.mode}`} />
        <MetricCard label="Stream Backlog" value={h.queue.stream_length} sub={h.queue.stream_name} />
        <MetricCard label="Pending Messages" value={h.queue.pending_messages} sub={`Group: ${h.queue.consumer_group}`} />
        <MetricCard label="Dead-Letter Count" value={h.queue.dead_letter_count} />
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Diagnostics</h3>
        <p style={{ fontSize: 13.5, color: "#171E19" }}>Redis: {h.redis.detail}</p>
        <p style={{ fontSize: 13.5, color: "#171E19" }}>
          Database: {h.database.connected ? "Healthy (SELECT 1 succeeded)" : h.database.detail}
        </p>
      </div>
    </div>
  );
}
