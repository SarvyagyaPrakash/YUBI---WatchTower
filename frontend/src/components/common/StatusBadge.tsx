export function StatusBadge({ status }: { status: string }) {
  const cls =
    status === "VERIFIED" || status === "PASS" || status === "ok" || status === "COMPLETED"
      ? "badge-green"
      : status === "CONFIRMED_VIOLATION" || status === "VIOLATION" || status === "CRITICAL" || status === "FAILED"
      ? "badge-red"
      : status === "DISAGREEMENT" || status === "HIGH" || status === "NEEDS_REVIEW"
      ? "badge-amber"
      : status === "INDETERMINATE"
      ? "badge-purple"
      : "badge-gray";

  return <span className={`badge ${cls}`}>{status}</span>;
}
