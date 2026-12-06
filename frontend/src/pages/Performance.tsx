import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { watchtowerApi } from "../api/endpoints";
import { MetricCard } from "../components/common/MetricCard";

export function Performance() {
  const queryClient = useQueryClient();
  const q = useQuery({ queryKey: ["benchmarks"], queryFn: watchtowerApi.getBenchmarks });
  const runMut = useMutation({
    mutationFn: () => watchtowerApi.runBenchmark("quick", 500),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["benchmarks"] }),
  });

  const runs = q.data?.runs ?? [];
  const latest = runs[0] as Record<string, unknown> | undefined;
  const modes = (latest?.modes as Array<Record<string, unknown>>) ?? [];
  const env = (latest?.environment as Record<string, unknown>) ?? {};

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Performance & Benchmarking</h2>
          <p>Measured throughput, P50/P95/P99 latency, and peak memory across Modes A–E.</p>
        </div>
        <button className="btn" onClick={() => runMut.mutate()} disabled={runMut.isPending}>
          {runMut.isPending ? "Benchmarking..." : "Run Quick Benchmark (500 calls)"}
        </button>
      </div>

      {!latest ? (
        <div className="notice">
          No interactive benchmark run recorded in this API session yet. Click{" "}
          <strong>Run Quick Benchmark</strong> to measure live throughput and latency.
        </div>
      ) : (
        <>
          <div className="grid-cards">
            <MetricCard label="Machine Model" value={String(env.machine_model ?? "-")} sub={`CPUs: ${String(env.cpu_count ?? "-")} | RAM: ${String(env.available_memory_gb ?? "-")} GB`} />
            <MetricCard label="Python" value={String(env.python_version ?? "-")} sub={String(env.os_version ?? "")} />
            <MetricCard label="Modes Measured" value={modes.length} />
          </div>

          <div className="card" style={{ marginBottom: 18 }}>
            <h3 style={{ marginTop: 0 }}>Throughput Comparison (Calls/sec)</h3>
            <div style={{ height: 240 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={modes}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#253355" />
                  <XAxis dataKey="mode" stroke="#93a4c7" fontSize={11} />
                  <YAxis stroke="#93a4c7" fontSize={11} />
                  <Tooltip />
                  <Bar dataKey="calls_per_second" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Measured Mode Metrics</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Mode</th>
                    <th>Calls</th>
                    <th>Calls/s</th>
                    <th>Avg (ms)</th>
                    <th>P50 (ms)</th>
                    <th>P95 (ms)</th>
                    <th>P99 (ms)</th>
                    <th>Peak Mem (MB)</th>
                  </tr>
                </thead>
                <tbody>
                  {modes.map((m) => (
                    <tr key={String(m.mode)}>
                      <td>{String(m.mode)}</td>
                      <td>{String(m.calls_processed)}</td>
                      <td>{String(m.calls_per_second)}</td>
                      <td>{String(m.avg_latency_ms)}</td>
                      <td>{String(m.p50_latency_ms)}</td>
                      <td>{String(m.p95_latency_ms)}</td>
                      <td>{String(m.p99_latency_ms)}</td>
                      <td>{String(m.peak_memory_mb)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
