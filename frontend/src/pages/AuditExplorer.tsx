import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { watchtowerApi } from "../api/endpoints";
import { StatusBadge } from "../components/common/StatusBadge";

export function AuditExplorer() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const [page, setPage] = useState(0);
  const limit = 15;

  const q = useQuery({
    queryKey: ["audits", search, status, severity, page],
    queryFn: () =>
      watchtowerApi.listAudits({
        search: search || undefined,
        status: status || undefined,
        severity: severity || undefined,
        limit,
        offset: page * limit,
      }),
  });

  const items = q.data?.items ?? [];
  const total = q.data?.total ?? 0;

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Audit Explorer</h2>
          <p>Search, filter, and inspect every dual-engine verification run.</p>
        </div>
      </div>

      <div className="card">
        <div className="filters-row">
          <input
            placeholder="Search call_id..."
            value={search}
            onChange={(e) => {
              setPage(0);
              setSearch(e.target.value);
            }}
          />
          <select
            value={status}
            onChange={(e) => {
              setPage(0);
              setStatus(e.target.value);
            }}
          >
            <option value="">All Statuses</option>
            <option value="VERIFIED">VERIFIED</option>
            <option value="CONFIRMED_VIOLATION">CONFIRMED_VIOLATION</option>
            <option value="DISAGREEMENT">DISAGREEMENT</option>
            <option value="INDETERMINATE">INDETERMINATE</option>
          </select>
          <select
            value={severity}
            onChange={(e) => {
              setPage(0);
              setSeverity(e.target.value);
            }}
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="INFO">INFO</option>
          </select>
        </div>

        {q.isLoading ? <div>Loading audits...</div> : null}
        {q.isError ? <div>Error loading audits: {String(q.error)}</div> : null}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Call ID</th>
                <th>Status</th>
                <th>Findings</th>
                <th>Violations</th>
                <th>Severity</th>
                <th>Duration (ms)</th>
                <th>Policy</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr
                  key={item.run_id}
                  className="clickable"
                  onClick={() => navigate(`/calls/${encodeURIComponent(item.call_id)}`)}
                >
                  <td>{item.call_id}</td>
                  <td><StatusBadge status={item.final_status} /></td>
                  <td>{item.total_findings}</td>
                  <td>{item.violations_count}</td>
                  <td><StatusBadge status={item.overall_severity} /></td>
                  <td>{item.execution_duration_ms.toFixed(3)}</td>
                  <td>{item.policy_version}</td>
                  <td>{new Date(item.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", marginTop: 14 }}>
          <span style={{ color: "#93a4c7", fontSize: 13 }}>
            Showing {items.length} of {total} audit runs
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="btn btn-secondary"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
            >
              Previous
            </button>
            <button
              className="btn btn-secondary"
              disabled={(page + 1) * limit >= total}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
