import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { watchtowerApi } from "../api/endpoints";
import { MetricCard } from "../components/common/MetricCard";
import { StatusBadge } from "../components/common/StatusBadge";

export function AdversarialLab() {
  const queryClient = useQueryClient();
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  const scnQ = useQuery({ queryKey: ["scenarios"], queryFn: watchtowerApi.listScenarios });
  const jobQ = useQuery({
    queryKey: ["job", activeJobId],
    queryFn: () => watchtowerApi.getJobStatus(activeJobId!),
    enabled: Boolean(activeJobId),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st === "COMPLETED" || st === "FAILED" ? false : 1000;
    },
  });

  const genMut = useMutation({
    mutationFn: watchtowerApi.generateScenarios,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      queryClient.invalidateQueries({ queryKey: ["audits"] });
    },
  });

  const runMut = useMutation({
    mutationFn: watchtowerApi.startAdversarialRun,
    onSuccess: (data) => setActiveJobId(data.job_id),
  });

  const data = scnQ.data;
  const scenarios = data?.scenarios ?? [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Adversarial Laboratory</h2>
          <p>7 adversarial attack categories, controlled mutations, Hypothesis properties & async jobs.</p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button className="btn btn-secondary" onClick={() => genMut.mutate()} disabled={genMut.isPending}>
            {genMut.isPending ? "Generating..." : "Audit & Persist Batch"}
          </button>
          <button className="btn" onClick={() => runMut.mutate()} disabled={runMut.isPending}>
            {runMut.isPending ? "Starting..." : "Run Adversarial Job"}
          </button>
        </div>
      </div>

      {genMut.isError ? <div className="notice">Batch error: {String(genMut.error)}</div> : null}
      {runMut.isError ? <div className="notice">Job start error: {String(runMut.error)}</div> : null}

      {activeJobId && jobQ.data ? (
        <div className="notice">
          Job <strong>{activeJobId}</strong> — Status: <StatusBadge status={String(jobQ.data.status)} />{" "}
          {jobQ.data.result ? `Result: ${JSON.stringify(jobQ.data.result)}` : null}
        </div>
      ) : null}

      <div className="grid-cards">
        <MetricCard label="Generated Scenarios" value={data?.total ?? 0} />
        <MetricCard label="Safe Scenarios" value={data?.safe_count ?? 0} />
        <MetricCard label="Unsafe Scenarios" value={data?.unsafe_count ?? 0} />
        <MetricCard label="Indeterminate" value={data?.indeterminate_count ?? 0} />
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Adversarial Corpus ({scenarios.length})</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Scenario ID</th>
                <th>Category</th>
                <th>Difficulty</th>
                <th>Expected Status</th>
                <th>Expected Violations</th>
                <th>Events</th>
              </tr>
            </thead>
            <tbody>
              {scenarios.map((s) => (
                <tr key={String(s.scenario_id)}>
                  <td>{String(s.scenario_id)}</td>
                  <td>{String(s.scenario_category)}</td>
                  <td>{String(s.difficulty_level)}</td>
                  <td><StatusBadge status={String(s.expected_status)} /></td>
                  <td>{(s.expected_violations as string[]).join(", ") || "None"}</td>
                  <td>{String(s.event_count)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
