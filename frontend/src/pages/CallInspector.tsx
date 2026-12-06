import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { watchtowerApi } from "../api/endpoints";
import { StatusBadge } from "../components/common/StatusBadge";

export function CallInspector() {
  const { callId = "" } = useParams();

  const detailQ = useQuery({
    queryKey: ["call-detail", callId],
    queryFn: () => watchtowerApi.getCallDetail(callId),
    enabled: Boolean(callId),
  });

  const eventsQ = useQuery({
    queryKey: ["call-events", callId],
    queryFn: () => watchtowerApi.getCallEvents(callId),
    enabled: Boolean(callId),
  });

  if (detailQ.isLoading || eventsQ.isLoading) return <div className="card">Loading call inspector...</div>;
  if (detailQ.isError || eventsQ.isError) return <div className="card">Failed to load call details.</div>;

  const audit = detailQ.data?.latest_audit;
  const events = eventsQ.data?.events ?? [];
  const violatingIds = new Set<string>(
    [
      ...(audit?.engine_a_result.findings.filter((f) => f.status === "VIOLATION").flatMap((f) => f.evidence_event_ids) ?? []),
      ...(audit?.engine_b_result.findings.filter((f) => f.status === "VIOLATION").flatMap((f) => f.evidence_event_ids) ?? []),
    ]
  );

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Call Inspector: {callId}</h2>
          <p>Sequence-ordered synthetic event timeline and independent Engine A / Engine B findings.</p>
        </div>
        <Link to="/audits" className="btn btn-secondary">Back to Explorer</Link>
      </div>

      {audit ? (
        <div className="notice" style={{ display: "flex", gap: 16, alignItems: "center" }}>
          <span>Final Status: <StatusBadge status={audit.final_status} /></span>
          <span>Severity: <StatusBadge status={audit.overall_severity} /></span>
          <span>Policy Version: <strong>{audit.policy_version}</strong></span>
          <span>Duration: <strong>{audit.execution_duration_ms.toFixed(3)} ms</strong></span>
        </div>
      ) : null}

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Engine A — Declarative Evaluator</h3>
          {audit?.engine_a_result.findings.map((f) => (
            <div key={f.finding_id} style={{ padding: "8px 0", borderBottom: "1px solid #D9DDD5" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <strong>{f.policy_id}</strong>
                <StatusBadge status={f.status} />
              </div>
              <div style={{ fontSize: 12.5, color: "#171E19", marginTop: 4 }}>{f.explanation}</div>
              {f.evidence_event_ids.length > 0 ? (
                <div style={{ fontSize: 11.5, color: "#555D57", marginTop: 2 }}>
                  Evidence: {f.evidence_event_ids.join(", ")}
                </div>
              ) : null}
            </div>
          ))}
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Engine B — State-Machine Verifier</h3>
          {audit?.engine_b_result.findings.map((f) => (
            <div key={f.finding_id} style={{ padding: "8px 0", borderBottom: "1px solid #D9DDD5" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <strong>{f.policy_id}</strong>
                <StatusBadge status={f.status} />
              </div>
              <div style={{ fontSize: 12.5, color: "#171E19", marginTop: 4 }}>{f.explanation}</div>
              {f.evidence_event_ids.length > 0 ? (
                <div style={{ fontSize: 11.5, color: "#555D57", marginTop: 2 }}>
                  Evidence: {f.evidence_event_ids.join(", ")}
                </div>
              ) : null}
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Conversation Event Timeline ({events.length} events)</h3>
        {events.map((ev) => {
          const isViol = violatingIds.has(ev.event_id);
          return (
            <div key={ev.event_id} className={`timeline-item ${isViol ? "violation" : ""}`}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <strong>
                  #{ev.sequence_number} — {ev.event_type} ({ev.actor})
                </strong>
                <span style={{ fontSize: 12, color: "#555D57" }}>
                  {ev.event_id} • {new Date(ev.occurred_at).toISOString()}
                </span>
              </div>
              {Object.keys(ev.payload).length > 0 ? (
                <pre style={{ margin: "6px 0 0", fontSize: 12, color: "#171E19", overflowX: "auto" }}>
                  {JSON.stringify(ev.payload)}
                </pre>
              ) : null}
              {isViol ? (
                <div style={{ marginTop: 6, fontSize: 12, color: "#f87171", fontWeight: 600 }}>
                  Flagged as violation evidence
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}
