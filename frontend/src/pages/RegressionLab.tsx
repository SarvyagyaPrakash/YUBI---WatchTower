import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { watchtowerApi } from "../api/endpoints";
import { StatusBadge } from "../components/common/StatusBadge";
import type { RegressionCase } from "../types/api";

export function RegressionLab() {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<RegressionCase | null>(null);

  const q = useQuery({ queryKey: ["regressions"], queryFn: watchtowerApi.listRegressions });
  const runMut = useMutation({
    mutationFn: watchtowerApi.runRegressions,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["regressions"] }),
  });

  const cases = q.data?.cases ?? [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Regression Laboratory</h2>
          <p>Version-controlled corpus of previously discovered defects and Hypothesis counterexamples.</p>
        </div>
        <button className="btn" onClick={() => runMut.mutate()} disabled={runMut.isPending}>
          {runMut.isPending ? "Running Suite..." : "Execute Regression Suite"}
        </button>
      </div>

      {runMut.data ? (
        <div className="notice">
          Regression Suite Executed: <strong>{runMut.data.passed}/{runMut.data.total}</strong> passed.
        </div>
      ) : null}

      <div className="card" style={{ marginBottom: 18 }}>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Case ID</th>
                <th>Description</th>
                <th>Prior A / B</th>
                <th>Expected</th>
                <th>Current</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.case_id} className="clickable" onClick={() => setSelected(c)}>
                  <td><strong>{c.case_id}</strong></td>
                  <td>{c.description}</td>
                  <td>{c.prior_engine_a} / {c.prior_engine_b}</td>
                  <td><StatusBadge status={c.expected_status} /></td>
                  <td><StatusBadge status={c.current_status} /></td>
                  <td><StatusBadge status={c.passing ? "PASS" : "FAILED"} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selected ? (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Trace Details: {selected.case_id}</h3>
          <pre style={{ fontSize: 12, overflowX: "auto", color: "#171E19", background: "#F7F7F2", padding: 12, border: "1px solid #D9DDD5" }}>
            {JSON.stringify(selected.event_trace, null, 2)}
          </pre>
        </div>
      ) : null}
    </div>
  );
}
