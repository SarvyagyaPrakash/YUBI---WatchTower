import { apiFetch } from "./client";
import type {
  AuditListItem,
  AuditResult,
  ComparisonSummary,
  ConversationEvent,
  DashboardSummary,
  DisagreementRecord,
  RegressionCase,
  SystemHealthResponse,
} from "../types/api";

export const watchtowerApi = {
  getDashboardSummary: (range = "24h") =>
    apiFetch<DashboardSummary>(`/api/v1/dashboard/summary?range=${encodeURIComponent(range)}`),
  getDashboardActivity: (limit = 15) =>
    apiFetch<{ total: number; items: AuditListItem[] }>(`/api/v1/dashboard/activity?limit=${limit}`),
  runDemo: () => apiFetch<{ conversations_processed: number; all_matched_expected: boolean }>("/api/v1/demo/run", { method: "POST" }),
  listAudits: (params: { status?: string; severity?: string; search?: string; limit?: number; offset?: number }) => {
    const q = new URLSearchParams();
    if (params.status) q.set("status", params.status);
    if (params.severity) q.set("severity", params.severity);
    if (params.search) q.set("search", params.search);
    q.set("limit", String(params.limit ?? 25));
    q.set("offset", String(params.offset ?? 0));
    return apiFetch<{ total: number; items: AuditListItem[] }>(`/api/v1/audits?${q.toString()}`);
  },
  getCallDetail: (callId: string) =>
    apiFetch<{ call: Record<string, unknown>; latest_audit: AuditResult | null }>(`/api/v1/calls/${encodeURIComponent(callId)}`),
  getCallEvents: (callId: string) =>
    apiFetch<{ call_id: string; total: number; events: ConversationEvent[] }>(`/api/v1/calls/${encodeURIComponent(callId)}/events`),
  getComparisons: () =>
    apiFetch<{ summary: ComparisonSummary; records: Array<Record<string, unknown>> }>("/api/v1/comparisons"),
  listDisagreements: () =>
    apiFetch<{ total: number; disagreements: DisagreementRecord[] }>("/api/v1/disagreements"),
  listReviews: () =>
    apiFetch<{ total: number; reviews: Array<Record<string, unknown>> }>("/api/v1/reviews"),
  submitReview: (
    disagreementId: string,
    payload: { decision: string; explanation: string; create_regression: boolean },
    reviewerToken: string
  ) =>
    apiFetch<Record<string, unknown>>(`/api/v1/disagreements/${encodeURIComponent(disagreementId)}/review`, {
      method: "POST",
      headers: { "X-Reviewer-Token": reviewerToken },
      body: JSON.stringify(payload),
    }),
  listScenarios: () =>
    apiFetch<{
      total: number;
      safe_count: number;
      unsafe_count: number;
      indeterminate_count: number;
      scenarios: Array<Record<string, unknown>>;
    }>("/api/v1/scenarios"),
  generateScenarios: () => apiFetch<{ generated: number; audited_and_persisted: number }>("/api/v1/scenarios/generate", { method: "POST" }),
  startAdversarialRun: () => apiFetch<{ job_id: string; status: string }>("/api/v1/adversarial-runs", { method: "POST" }),
  getJobStatus: (jobId: string) => apiFetch<Record<string, unknown>>(`/api/v1/jobs/${encodeURIComponent(jobId)}`),
  listRegressions: () => apiFetch<{ total: number; cases: RegressionCase[] }>("/api/v1/regressions"),
  runRegressions: () => apiFetch<{ total: number; passed: number; failed: number; cases: RegressionCase[] }>("/api/v1/regressions/run", { method: "POST" }),
  getBenchmarks: () => apiFetch<{ runs: Array<Record<string, unknown>> }>("/api/v1/benchmarks"),
  runBenchmark: (profile: string, calls?: number) =>
    apiFetch<Record<string, unknown>>("/api/v1/benchmarks/run", {
      method: "POST",
      body: JSON.stringify({ profile, calls }),
    }),
  getSystemHealth: () => apiFetch<SystemHealthResponse>("/api/v1/system/health"),
};
