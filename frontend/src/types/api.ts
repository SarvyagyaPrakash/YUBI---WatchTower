export type FinalAuditStatus =
  | "VERIFIED"
  | "CONFIRMED_VIOLATION"
  | "DISAGREEMENT"
  | "INDETERMINATE";

export type FindingStatus = "PASS" | "VIOLATION" | "INDETERMINATE" | "NOT_APPLICABLE";
export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "INFO";

export interface DashboardSummary {
  total_calls_received: number;
  calls_processed: number;
  verified_calls: number;
  confirmed_violations: number;
  disagreements: number;
  indeterminate_calls: number;
  calls_processing: number;
  failed_attempts: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
  calls_per_second: number;
  redis_queue_backlog: number;
  violations_by_policy: Array<{ policy_id: string; count: number }>;
  agreement_vs_disagreement: Array<{ name: string; value: number }>;
  synthetic_data_label: string;
}

export interface AuditListItem {
  run_id: string;
  call_id: string;
  final_status: FinalAuditStatus;
  overall_severity: Severity;
  total_findings: number;
  violations_count: number;
  disagreements_count: number;
  execution_duration_ms: number;
  policy_version: string;
  created_at: string;
}

export interface Finding {
  finding_id: string;
  call_id: string;
  policy_id: string;
  checker_id: string;
  status: FindingStatus;
  severity: Severity;
  explanation: string;
  evidence_event_ids: string[];
  policy_version: string;
  evaluation_timestamp: string;
}

export interface DisagreementRecord {
  disagreement_id: string;
  call_id: string;
  run_id: string;
  policy_id: string;
  severity: Severity;
  engine_a_status: FindingStatus | null;
  engine_b_status: FindingStatus | null;
  engine_a_explanation: string | null;
  engine_b_explanation: string | null;
  reason: string;
  created_at: string;
}

export interface AuditResult {
  run_id: string;
  call_id: string;
  engine_a_result: {
    checker_id: string;
    findings: Finding[];
    execution_duration_ms: number;
    error_message: string | null;
  };
  engine_b_result: {
    checker_id: string;
    findings: Finding[];
    execution_duration_ms: number;
    error_message: string | null;
  };
  final_status: FinalAuditStatus;
  overall_severity: Severity;
  total_findings: number;
  violations_count: number;
  disagreements: DisagreementRecord[];
  execution_duration_ms: number;
  policy_version: string;
  dataset_version: string;
  created_at: string;
}

export interface ConversationEvent {
  event_id: string;
  call_id: string;
  sequence_number: number;
  occurred_at: string;
  event_type: string;
  actor: string;
  payload: Record<string, unknown>;
  schema_version: string;
  source: string;
  transcript_text: string | null;
}

export interface ComparisonSummary {
  total_scenarios: number;
  safe_scenarios: number;
  unsafe_scenarios: number;
  indeterminate_scenarios: number;
  engine_agreement_rate: number;
  overall_disagreement_rate: number;
  avg_execution_time_ms: number;
  p95_execution_time_ms: number;
  engine_a: EngineMetrics;
  engine_b: EngineMetrics;
}

export interface EngineMetrics {
  engine_id: string;
  labelled_count: number;
  true_positives: number;
  true_negatives: number;
  false_positives: number;
  false_negatives: number;
  precision: number;
  recall: number;
  f1_score: number;
  accuracy: number;
  false_positive_rate: number;
  false_negative_rate: number;
}

export interface RegressionCase {
  case_id: string;
  call_id: string;
  description: string;
  policy_version: string;
  expected_status: FinalAuditStatus;
  expected_violations: string[];
  prior_engine_a: string;
  prior_engine_b: string;
  current_status: FinalAuditStatus;
  passing: boolean;
  event_trace: ConversationEvent[];
}

export interface SystemHealthResponse {
  status: string;
  database: { status: string; connected: boolean; backend?: string; detail?: string };
  redis: { status: string; connected: boolean; mode: string; detail: string };
  queue: {
    redis_mode: string;
    connected: boolean;
    stream_name: string;
    consumer_group: string;
    stream_length: number;
    pending_messages: number;
    dead_letter_count: number;
  };
}
