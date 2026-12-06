export function HowItWorks() {
  const sections = [
    ["A. What Problem Are We Solving?", "Autonomous AI voice agents handle sensitive customer data, call recording, financial refunds, and human escalations. At 100,000 daily calls, a single silent logic bug or unverified LLM judge can leak data or issue unauthorized refunds. WatchTower continuously audits agent telemetry against deterministic safety invariants."],
    ["B. What Is an Invariant?", "An invariant is a rule that must NEVER be broken—for example: no sensitive data disclosed before identity verification (INV-001), no recording without consent (INV-002), no refund above $100 without human approval (INV-003), and no duplicate execution of the same transaction ID (INV-004)."],
    ["C. What Are Engine A and Engine B?", "Engine A is a declarative policy evaluator that extracts structured facts from a normalized trace and evaluates rule predicates. Engine B is an independent deterministic state machine that replays events one-by-one and tracks conversation state transitions. Neither engine imports or calls the other."],
    ["D. What Is Differential Verification?", "Comparing Engine A and Engine B on the exact same trace exposes subtle bugs when they disagree (DISAGREEMENT). Agreement alone does not prove correctness, so WatchTower also measures both engines against an independent ground-truth oracle."],
    ["E. What Is Adversarial Testing?", "WatchTower actively generates 7 categories of attacks (identity, consent, authorization, duplicate actions, event ordering, escalation, and untrusted customer prompt injections) plus 8 controlled mutations and 8 metamorphic relations."],
    ["F. What Is Hypothesis?", "Hypothesis is a property-based and stateful testing library that explores random legal and illegal event transitions and shrinks any failing sequence down to the minimal reproducible counterexample."],
    ["G. What Is Redis?", "Redis Streams decouple event ingestion from audit execution using consumer groups (XREADGROUP), acknowledgements (XACK), pending recovery (XAUTOCLAIM), and dead-letter queues."],
    ["H. What Is LangGraph?", "LangGraph orchestrates the deterministic 11-node audit workflow with persistent checkpoints and human-in-the-loop interruption/resumption when disagreements occur."],
    ["I. What Is PostgreSQL?", "PostgreSQL is the authoritative permanent source of truth storing calls, events, transactional outbox records, audit runs, findings, disagreements, immutable human reviews, and checkpoints."],
    ["J. What Is FastAPI?", "FastAPI validates incoming payloads with Pydantic v2, exposes REST + OpenAPI endpoints, enforces reviewer authorization, and streams real-time SSE updates."],
    ["K. What Is React?", "This React + TypeScript + Vite web application visualizes live metrics, call timelines, engine comparisons, human review workflows, adversarial labs, and benchmarks."],
    ["L. What Happens When a Policy Is Violated?", "1) Event stored in PostgreSQL + Outbox -> 2) Dispatched to Redis Stream -> 3) Worker runs LangGraph -> 4) Engine A & B both flag VIOLATION -> 5) Differential Comparator marks CONFIRMED_VIOLATION -> 6) Evidence event_id is highlighted in Call Inspector."],
  ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>How WatchTower Works</h2>
          <p>End-to-end architectural and safety verification guide.</p>
        </div>
      </div>

      <div className="grid-2">
        {sections.map(([title, body]) => (
          <div className="card" key={title}>
            <h3 style={{ marginTop: 0, fontSize: 16 }}>{title}</h3>
            <p style={{ margin: 0, fontSize: 13.5, color: "#171E19" }}>{body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
