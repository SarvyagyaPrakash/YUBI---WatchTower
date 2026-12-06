import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { watchtowerApi } from "../api/endpoints";
import { StatusBadge } from "../components/common/StatusBadge";

export function DisagreementReview() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string>("");
  const [decision, setDecision] = useState("CONFIRM_ENGINE_B");
  const [explanation, setExplanation] = useState("");
  const [token, setToken] = useState("watchtower-demo-reviewer-token");
  const [createRegression, setCreateRegression] = useState(true);
  const [feedback, setFeedback] = useState<string | null>(null);

  const disQ = useQuery({ queryKey: ["disagreements"], queryFn: watchtowerApi.listDisagreements });
  const revQ = useQuery({ queryKey: ["reviews"], queryFn: watchtowerApi.listReviews });

  const submitMut = useMutation({
    mutationFn: () =>
      watchtowerApi.submitReview(
        selectedId,
        { decision, explanation, create_regression: createRegression },
        token
      ),
    onSuccess: (data) => {
      setFeedback(`Review ${String(data.review_id)} saved.`);
      setExplanation("");
      queryClient.invalidateQueries({ queryKey: ["reviews"] });
      queryClient.invalidateQueries({ queryKey: ["disagreements"] });
    },
    onError: (err) => {
      setFeedback(`Review rejected: ${String(err)}`);
    },
  });

  const disagreements = disQ.data?.disagreements ?? [];
  const reviews = revQ.data?.reviews ?? [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Disagreement Review (Human-in-the-Loop)</h2>
          <p>Inspect engine disagreements, submit authorized decisions, and resume paused LangGraph workflows.</p>
        </div>
      </div>

      <div className="notice">
        Demo Authentication Notice: Local review uses <code>X-Reviewer-Token</code> (seeded demo
        token: <code>watchtower-demo-reviewer-token</code>), not enterprise SSO.
      </div>

      {feedback ? <div className="notice">{feedback}</div> : null}

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Unresolved Disagreements ({disagreements.length})</h3>
          {disagreements.length === 0 ? (
            <p style={{ color: "#555D57" }}>No engine disagreements currently flagged.</p>
          ) : (
            disagreements.map((d) => (
              <div
                key={d.disagreement_id}
                onClick={() => setSelectedId(d.disagreement_id)}
                style={{
                  padding: 12,
                  borderRadius: 3,
                  border: selectedId === d.disagreement_id ? "2px solid #171E19" : "1px solid #D9DDD5",
                  background: selectedId === d.disagreement_id ? "#FFE17C" : "#F7F7F2",
                  marginBottom: 10,
                  cursor: "pointer",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <strong>{d.call_id} ({d.policy_id})</strong>
                  <StatusBadge status={d.severity} />
                </div>
                <div style={{ fontSize: 12.5, color: "#171E19", marginTop: 4 }}>{d.reason}</div>
              </div>
            ))
          )}
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Submit Reviewer Decision</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <input
              placeholder="Disagreement ID"
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
            />
            <input
              placeholder="Reviewer Token"
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
            <select value={decision} onChange={(e) => setDecision(e.target.value)}>
              <option value="CONFIRM_ENGINE_A">CONFIRM_ENGINE_A</option>
              <option value="CONFIRM_ENGINE_B">CONFIRM_ENGINE_B</option>
              <option value="MARK_BOTH_INCORRECT">MARK_BOTH_INCORRECT</option>
              <option value="MARK_INSUFFICIENT_EVIDENCE">MARK_INSUFFICIENT_EVIDENCE</option>
              <option value="MARK_POLICY_AMBIGUOUS">MARK_POLICY_AMBIGUOUS</option>
            </select>
            <textarea
              rows={3}
              placeholder="Written explanation (min 5 characters)..."
              value={explanation}
              onChange={(e) => setExplanation(e.target.value)}
            />
            <label style={{ fontSize: 13 }}>
              <input
                type="checkbox"
                checked={createRegression}
                onChange={(e) => setCreateRegression(e.target.checked)}
              />{" "}
              Create regression case reference
            </label>
            <button
              className="btn"
              disabled={!selectedId || explanation.length < 5 || submitMut.isPending}
              onClick={() => submitMut.mutate()}
            >
              {submitMut.isPending ? "Submitting..." : "Submit Review"}
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Immutable Review History ({reviews.length})</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Review ID</th>
                <th>Call ID</th>
                <th>Reviewer</th>
                <th>Decision</th>
                <th>Explanation</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {reviews.map((r) => (
                <tr key={String(r.review_id)}>
                  <td>{String(r.review_id)}</td>
                  <td>{String(r.call_id)}</td>
                  <td>{String(r.reviewer_id)}</td>
                  <td>{String(r.decision)}</td>
                  <td>{String(r.explanation)}</td>
                  <td>{new Date(String(r.created_at)).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
