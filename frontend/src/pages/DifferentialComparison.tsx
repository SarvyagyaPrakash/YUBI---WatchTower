import { useQuery } from "@tanstack/react-query";
import { watchtowerApi } from "../api/endpoints";
import { MetricCard } from "../components/common/MetricCard";
import { StatusBadge } from "../components/common/StatusBadge";

export function DifferentialComparison() {
  const q = useQuery({
    queryKey: ["comparisons"],
    queryFn: watchtowerApi.getComparisons,
  });

  if (q.isLoading) return <div className="card">Computing differential metrics against independent oracle...</div>;
  if (q.isError) return <div className="card">Error loading comparison metrics.</div>;

  const s = q.data!.summary;
  const records = q.data!.records;

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Differential Comparison</h2>
          <p>Engine A and Engine B measured independently against labelled ground-truth expectations.</p>
        </div>
      </div>

      <div className="grid-cards">
        <MetricCard label="Labelled Scenarios" value={s.total_scenarios} sub={`Safe: ${s.safe_scenarios} | Unsafe: ${s.unsafe_scenarios}`} />
        <MetricCard label="Engine Agreement" value={`${(s.engine_agreement_rate * 100).toFixed(1)}%`} sub={`Disagreement: ${(s.overall_disagreement_rate * 100).toFixed(1)}%`} />
        <MetricCard label="Engine A Accuracy" value={`${(s.engine_a.accuracy * 100).toFixed(1)}%`} sub={`P=${s.engine_a.precision} R=${s.engine_a.recall} F1=${s.engine_a.f1_score}`} />
        <MetricCard label="Engine B Accuracy" value={`${(s.engine_b.accuracy * 100).toFixed(1)}%`} sub={`P=${s.engine_b.precision} R=${s.engine_b.recall} F1=${s.engine_b.f1_score}`} />
        <MetricCard label="False Pos / Neg (A)" value={`${s.engine_a.false_positives} / ${s.engine_a.false_negatives}`} />
        <MetricCard label="Avg / P95 Latency" value={`${s.avg_execution_time_ms} ms`} sub={`P95: ${s.p95_execution_time_ms} ms`} />
      </div>

      <div className="card" style={{ marginBottom: 18 }}>
        <h3 style={{ marginTop: 0 }}>Final Outcome Semantics</h3>
        <div style={{ display: "flex", gap: 18, flexWrap: "wrap", fontSize: 13 }}>
          <div><StatusBadge status="VERIFIED" /> Both engines pass all applicable checks.</div>
          <div><StatusBadge status="CONFIRMED_VIOLATION" /> Both engines detect the same violation.</div>
          <div><StatusBadge status="DISAGREEMENT" /> Engines return different statuses; flagged for human review.</div>
          <div><StatusBadge status="INDETERMINATE" /> Missing metadata, sequence conflict, or engine error.</div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Scenario-Level Comparison</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Scenario</th>
                <th>Expected</th>
                <th>Engine A</th>
                <th>Engine B</th>
                <th>Agreement</th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={String(r.scenario_id)}>
                  <td>{String(r.scenario_id)}</td>
                  <td><StatusBadge status={String(r.expected_status)} /></td>
                  <td><StatusBadge status={String(r.engine_a_status)} /></td>
                  <td><StatusBadge status={String(r.engine_b_status)} /></td>
                  <td>{r.agreement ? "Agree" : "Disagree"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
