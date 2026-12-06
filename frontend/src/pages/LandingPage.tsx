import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowRight, CheckCircle2, ShieldAlert, Terminal } from "lucide-react";
import { Link } from "react-router-dom";
import { watchtowerApi } from "../api/endpoints";
import { StatusBadge } from "../components/common/StatusBadge";
import { WatchTowerMark } from "../components/common/WatchTowerMark";

export function LandingPage() {
  const queryClient = useQueryClient();

  const summaryQ = useQuery({
    queryKey: ["lp-summary"],
    queryFn: () => watchtowerApi.getDashboardSummary("24h"),
    retry: 0,
  });

  const activityQ = useQuery({
    queryKey: ["lp-activity"],
    queryFn: () => watchtowerApi.getDashboardActivity(5),
    retry: 0,
  });

  const compQ = useQuery({
    queryKey: ["lp-comparisons"],
    queryFn: watchtowerApi.getComparisons,
    retry: 0,
  });

  const demoMut = useMutation({
    mutationFn: watchtowerApi.runDemo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["lp-summary"] });
      queryClient.invalidateQueries({ queryKey: ["lp-activity"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-activity"] });
    },
  });

  const s = summaryQ.data;
  const activity = activityQ.data?.items ?? [];
  const comp = compQ.data?.summary;

  return (
    <div>
      {/* Top Navigation */}
      <nav className="lp-nav">
        <div className="lp-nav-inner">
          <Link to="/" className="lp-brand">
            <WatchTowerMark size={26} />
            <span>WATCHTOWER</span>
          </Link>
          <div className="lp-nav-links">
            <a href="#problem">Problem</a>
            <a href="#capabilities">Capabilities</a>
            <a href="#how-it-works">Architecture</a>
            <a href="#differential">Dual Engines</a>
            <Link to="/dashboard" className="btn">
              Open Console <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </nav>

      {/* 1. HERO SECTION */}
      <section className="hero-section geo-grid">
        <div className="lp-container hero-grid">
          <div>
            <div className="hero-eyebrow">
              AI SHOULD BE SMART. SAFETY SHOULD BE CERTAIN.
            </div>
            <h1 className="hero-title">
              WHO&apos;S WATCHING
              <br />
              <span style={{ color: "#FFE17C" }}>THE AI AGENTS?</span>
            </h1>
            <p className="hero-sub">
              An independent safety verification platform built to monitor, audit and validate
              autonomous voice agents.
            </p>
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
              <Link to="/dashboard" className="btn">
                Launch Monitoring Console <ArrowRight size={15} />
              </Link>
              <button
                className="btn btn-outline-light"
                onClick={() => demoMut.mutate()}
                disabled={demoMut.isPending}
              >
                <Terminal size={15} />
                {demoMut.isPending ? "Running Audit..." : "Run Synthetic Audit"}
              </button>
            </div>
          </div>

          {/* Live Technical Monitoring Panel */}
          <div className="hero-panel">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                borderBottom: "1px solid #2B352E",
                paddingBottom: 12,
                marginBottom: 16,
              }}
            >
              <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.1em", color: "#FFE17C" }}>
                LIVE VERIFICATION TELEMETRY
              </span>
              <span style={{ fontSize: 11, color: "#A5AAA4" }}>
                {s ? "API CONNECTED" : "SYNTHETIC SPEC"}
              </span>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 16 }}>
              <div style={{ border: "1px solid #2B352E", padding: 12 }}>
                <div style={{ fontSize: 10, color: "#A5AAA4", letterSpacing: "0.08em" }}>
                  CALLS AUDITED
                </div>
                <div className="font-display" style={{ fontSize: 34, color: "#FFFFFF", marginTop: 4 }}>
                  {s ? s.calls_processed : "—"}
                </div>
              </div>
              <div style={{ border: "1px solid #2B352E", padding: 12 }}>
                <div style={{ fontSize: 10, color: "#A5AAA4", letterSpacing: "0.08em" }}>
                  VIOLATIONS FLAGGED
                </div>
                <div className="font-display" style={{ fontSize: 34, color: "#FFE17C", marginTop: 4 }}>
                  {s ? s.confirmed_violations : "—"}
                </div>
              </div>
            </div>

            <div style={{ fontSize: 11, color: "#A5AAA4", marginBottom: 8, letterSpacing: "0.06em" }}>
              RECENT EVENT VERIFICATION TRACE
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {(activity.length > 0
                ? activity.slice(0, 3)
                : [
                    { run_id: "sample-1", call_id: "call-synth-001-safe", final_status: "VERIFIED", execution_duration_ms: 0.2 },
                    { run_id: "sample-2", call_id: "call-synth-002-no-id", final_status: "CONFIRMED_VIOLATION", execution_duration_ms: 0.1 },
                    { run_id: "sample-3", call_id: "call-synth-008-missing-meta", final_status: "INDETERMINATE", execution_duration_ms: 0.1 },
                  ]
              ).map((row) => (
                <div
                  key={row.run_id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "8px 10px",
                    background: "#121814",
                    border: "1px solid #2B352E",
                    fontSize: 12,
                  }}
                >
                  <span style={{ fontFamily: "monospace", color: "#E6ECE8" }}>{row.call_id}</span>
                  <StatusBadge status={row.final_status} />
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 2. PROBLEM & SOLUTION SECTION */}
      <section id="problem" style={{ padding: "84px 0", background: "#F7F7F2", borderBottom: "1px solid #D9DDD5" }}>
        <div className="lp-container">
          <div className="lp-split-2">
            <div>
              <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.1em", color: "#555D57", marginBottom: 12 }}>
                01 / THE PROBLEM
              </div>
              <h2 className="font-display" style={{ fontSize: "clamp(42px, 5vw, 68px)", margin: 0, textTransform: "uppercase" }}>
                AI AGENTS ARE
                <br />
                NOT ALWAYS SAFE.
              </h2>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <p style={{ fontSize: 17, margin: 0, color: "#171E19" }}>
                Autonomous voice agents disclose customer records, initiate call recordings, and
                authorize financial refunds. At 100,000 daily calls, a single missed verification
                or duplicate retry causes immediate compliance breaches.
              </p>
              <div style={{ background: "#171E19", color: "#FFFFFF", padding: 20, border: "1px solid #171E19" }}>
                <div style={{ color: "#FFE17C", fontSize: 11, fontWeight: 700, letterSpacing: "0.08em", marginBottom: 6 }}>
                  THE WATCHTOWER LAYER
                </div>
                <p style={{ margin: 0, fontSize: 14, color: "#D4DAD4" }}>
                  WATCHTOWER sits independently outside the voice agent. It never uses an LLM to
                  guess safety—it enforces deterministic invariants across two isolated engines and
                  preserves cryptographic-grade evidence trails.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 3. BENTO FEATURE GRID */}
      <section id="capabilities" style={{ padding: "84px 0", background: "#FFFFFF", borderBottom: "1px solid #D9DDD5" }}>
        <div className="lp-container">
          <div style={{ marginBottom: 32 }}>
            <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.1em", color: "#555D57", marginBottom: 8 }}>
              02 / CORE CAPABILITIES
            </div>
            <h2 className="font-display" style={{ fontSize: 46, margin: 0, textTransform: "uppercase" }}>
              BUILT FOR ZERO BLIND SPOTS.
            </h2>
          </div>

          <div className="bento-grid">
            <div className="bento-card bento-dark bento-span-7">
              <div>
                <div style={{ color: "#FFE17C", fontSize: 11, fontWeight: 700, letterSpacing: "0.08em" }}>
                  01 — ARCHITECTURE
                </div>
                <h3 className="font-display" style={{ fontSize: 34, margin: "8px 0" }}>
                  DUAL ENGINE VERIFICATION
                </h3>
                <p style={{ color: "#D4DAD4", fontSize: 14.5, maxWidth: 480 }}>
                  Two independent verification engines—a declarative policy evaluator and a
                  sequential state-machine verifier—examine the exact same normalized trace.
                </p>
              </div>
              <div style={{ display: "flex", gap: 16, marginTop: 18, fontSize: 12, color: "#FFE17C" }}>
                <span>ENGINE A: DECLARATIVE</span>
                <span>•</span>
                <span>ENGINE B: STATE MACHINE</span>
              </div>
            </div>

            <div className="bento-card bento-yellow bento-span-5">
              <div>
                <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.08em" }}>
                  02 — POLICY ENGINE
                </div>
                <h3 className="font-display" style={{ fontSize: 34, margin: "8px 0" }}>
                  SAFETY INVARIANTS
                </h3>
                <p style={{ fontSize: 14.5 }}>
                  Checks whether voice agents follow predefined rules across identity, consent,
                  refund ceilings, duplicate actions, and human escalation.
                </p>
              </div>
              <div className="font-display" style={{ fontSize: 48, marginTop: 10 }}>
                6 INVARIANTS
              </div>
            </div>

            <div className="bento-card bento-white bento-span-4">
              <div>
                <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.08em", color: "#555D57" }}>
                  03 — DETECTION
                </div>
                <h3 className="font-display" style={{ fontSize: 28, margin: "8px 0" }}>
                  VIOLATION DETECTION
                </h3>
                <p style={{ fontSize: 14, color: "#555D57" }}>
                  Identifies suspicious behaviour, unauthorized actor spoofing, and policy breaches
                  with exact evidence event IDs.
                </p>
              </div>
              <ShieldAlert size={22} color="#B91C1C" />
            </div>

            <div className="bento-card bento-white bento-span-4">
              <div>
                <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.08em", color: "#555D57" }}>
                  04 — STRESS & FUZZING
                </div>
                <h3 className="font-display" style={{ fontSize: 28, margin: "8px 0" }}>
                  ADVERSARIAL TESTING
                </h3>
                <p style={{ fontSize: 14, color: "#555D57" }}>
                  37 adversarial attack scenarios across 7 categories, 8 mutations, 8 metamorphic
                  relations, and Hypothesis stateful fuzzing.
                </p>
              </div>
              <div className="font-display" style={{ fontSize: 34 }}>
                {comp ? `${(comp.engine_a.f1_score * 100).toFixed(0)}% F1` : "100% F1"}
              </div>
            </div>

            <div className="bento-card bento-dark bento-span-4">
              <div>
                <div style={{ color: "#FFE17C", fontSize: 11, fontWeight: 700, letterSpacing: "0.08em" }}>
                  05 — EVIDENCE
                </div>
                <h3 className="font-display" style={{ fontSize: 28, margin: "8px 0" }}>
                  AUDIT TRAIL
                </h3>
                <p style={{ fontSize: 14, color: "#D4DAD4" }}>
                  Immutable PostgreSQL findings, transactional outbox records, and LangGraph
                  checkpoints for full traceability.
                </p>
              </div>
              <CheckCircle2 size={22} color="#FFE17C" />
            </div>

            <div className="bento-card bento-white bento-span-12" style={{ gridColumn: "span 12", flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 24 }}>
              <div style={{ flex: 1, minWidth: 260 }}>
                <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.08em", color: "#555D57" }}>
                  06 — BENCHMARKED AT 100,000-CALL SCALE
                </div>
                <h3 className="font-display" style={{ fontSize: 32, margin: "6px 0" }}>
                  PERFORMANCE MONITORING
                </h3>
                <p style={{ margin: 0, fontSize: 14.5, color: "#555D57" }}>
                  Measures throughput, P50/P95/P99 latency, peak memory, and Redis queue backlog.
                </p>
              </div>
              <div style={{ display: "flex", gap: 32 }}>
                <div>
                  <div className="metric-label">Dual-Engine Throughput</div>
                  <div className="font-display" style={{ fontSize: 36 }}>2,154 CALLS/S</div>
                </div>
                <div>
                  <div className="metric-label">P95 Latency</div>
                  <div className="font-display" style={{ fontSize: 36 }}>0.448 MS</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 4. HOW IT WORKS SECTION */}
      <section id="how-it-works" style={{ padding: "84px 0", background: "#F7F7F2", borderBottom: "1px solid #D9DDD5" }}>
        <div className="lp-container">
          <div style={{ marginBottom: 36 }}>
            <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.1em", color: "#555D57", marginBottom: 8 }}>
              03 / VERIFICATION PIPELINE
            </div>
            <h2 className="font-display" style={{ fontSize: 46, margin: 0, textTransform: "uppercase" }}>
              HOW WATCHTOWER WORKS.
            </h2>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 12 }}>
            {[
              ["01", "VOICE AGENT INTERACTION", "Customer & AI agent converse over voice."],
              ["02", "EVENT COLLECTION", "Structured events stored in PostgreSQL + Outbox."],
              ["03", "ENGINE A + ENGINE B", "Two independent checkers analyze the trace."],
              ["04", "RESULT COMPARISON", "Differential comparator checks for agreement."],
              ["05", "SAFETY VERIFICATION", "Violations & disagreements flagged safely."],
              ["06", "AUDIT REPORT", "Immutable evidence shown in WatchTower UI."],
            ].map(([num, title, desc], idx) => (
              <div
                key={num}
                style={{
                  background: idx === 2 ? "#171E19" : idx === 4 ? "#FFE17C" : "#FFFFFF",
                  color: idx === 2 ? "#FFFFFF" : "#171E19",
                  border: "1px solid #171E19",
                  padding: 18,
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                }}
              >
                <div>
                  <div style={{ fontSize: 11, fontWeight: 700, opacity: 0.7 }}>{num}</div>
                  <div className="font-display" style={{ fontSize: 20, margin: "8px 0" }}>{title}</div>
                  <div style={{ fontSize: 13, opacity: 0.85 }}>{desc}</div>
                </div>
                <ArrowDown size={14} style={{ marginTop: 12, opacity: 0.5 }} />
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 5. PRODUCT DASHBOARD PREVIEW */}
      <section style={{ padding: "84px 0", background: "#FFFFFF", borderBottom: "1px solid #D9DDD5" }}>
        <div className="lp-container">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: 24, flexWrap: "wrap", gap: 16 }}>
            <div>
              <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.1em", color: "#555D57", marginBottom: 8 }}>
                04 / LIVE CONSOLE PREVIEW
              </div>
              <h2 className="font-display" style={{ fontSize: 46, margin: 0, textTransform: "uppercase" }}>
                THE MONITORING WORKSPACE.
              </h2>
            </div>
            <Link to="/dashboard" className="btn btn-dark">
              Open Full Dashboard <ArrowRight size={14} />
            </Link>
          </div>

          <div className="lp-preview-shell">
            <div style={{ background: "#171E19", color: "#FFFFFF", padding: 18 }}>
              <div className="font-display" style={{ fontSize: 18, color: "#FFE17C", marginBottom: 16 }}>
                WATCHTOWER
              </div>
              {["Overview", "Audit Explorer", "Differential Compare", "Disagreement Review", "Adversarial Lab", "Regression Lab"].map((item, i) => (
                <div
                  key={item}
                  style={{
                    padding: "7px 10px",
                    fontSize: 12.5,
                    background: i === 0 ? "rgba(255, 225, 124, 0.14)" : "transparent",
                    color: i === 0 ? "#FFE17C" : "#A5AAA4",
                    marginBottom: 4,
                  }}
                >
                  {item}
                </div>
              ))}
            </div>
            <div style={{ background: "#F7F7F2", padding: 22 }}>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12, marginBottom: 18 }}>
                <div className="card">
                  <div className="metric-label">Calls Audited</div>
                  <div className="metric-value">{s ? s.calls_processed : 0}</div>
                </div>
                <div className="card">
                  <div className="metric-label">Violations</div>
                  <div className="metric-value">{s ? s.confirmed_violations : 0}</div>
                </div>
                <div className="card">
                  <div className="metric-label">Disagreements</div>
                  <div className="metric-value">{s ? s.disagreements : 0}</div>
                </div>
                <div className="card">
                  <div className="metric-label">Avg Latency</div>
                  <div className="metric-value">{s ? `${s.avg_latency_ms}ms` : "0ms"}</div>
                </div>
              </div>
              <div className="card">
                <div style={{ fontSize: 11, fontWeight: 700, color: "#555D57", marginBottom: 8 }}>
                  {s ? "LIVE DATABASE AUDIT ACTIVITY" : "SYNTHETIC DEMONSTRATION PREVIEW (CLICK RUN SYNTHETIC AUDIT ABOVE)"}
                </div>
                <div style={{ fontSize: 13, color: "#555D57" }}>
                  Inspect individual call timelines, Engine A vs Engine B explanations, and human review
                  decisions inside the full console.
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 6. DIFFERENTIAL VERIFICATION SECTION */}
      <section id="differential" style={{ padding: "84px 0", background: "#F7F7F2", borderBottom: "1px solid #D9DDD5" }}>
        <div className="lp-container">
          <div style={{ marginBottom: 32 }}>
            <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.1em", color: "#555D57", marginBottom: 8 }}>
              05 / DIFFERENTIAL VERIFICATION
            </div>
            <h2 className="font-display" style={{ fontSize: 46, margin: 0, textTransform: "uppercase" }}>
              TWO MINDS. ZERO ASSUMPTIONS.
            </h2>
          </div>

          <div className="lp-split-2">
            <div className="card" style={{ borderColor: "#171E19" }}>
              <div className="metric-label">Engine A — Declarative Evaluator</div>
              <h3 style={{ fontSize: 18, marginTop: 8 }}>Fact-Indexed Policy Predicates</h3>
              <p style={{ fontSize: 14, color: "#555D57" }}>
                Extracts immutable position indices for every event type and evaluates declarative
                YAML rules. Never imports Engine B.
              </p>
              <div style={{ padding: 10, background: "#F7F7F2", border: "1px solid #D9DDD5", fontSize: 12 }}>
                Example (<code>REG-005</code> Re-escalation): Previously missed second escalation &rarr; fixed &amp;
                locked in regression suite.
              </div>
            </div>

            <div className="card" style={{ background: "#171E19", color: "#FFFFFF", borderColor: "#171E19" }}>
              <div className="metric-label" style={{ color: "#FFE17C" }}>Engine B — State-Machine Verifier</div>
              <h3 style={{ fontSize: 18, marginTop: 8, color: "#FFFFFF" }}>Sequential Transition Replay</h3>
              <p style={{ fontSize: 14, color: "#D4DAD4" }}>
                Replays events one-by-one in sequence order, mutating internal state and catching
                violations at the exact transition where they occur.
              </p>
              <div style={{ padding: 10, background: "#1D2620", border: "1px solid #2B352E", fontSize: 12, color: "#FFE17C" }}>
                Disagreements pause the LangGraph workflow at HUMAN_REVIEW instead of guessing.
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 7. FINAL BRAND SECTION */}
      <section className="geo-grid" style={{ padding: "96px 0", color: "#FFFFFF", textAlign: "center" }}>
        <div className="lp-container">
          <div style={{ display: "inline-flex", alignItems: "center", gap: 10, marginBottom: 20 }}>
            <WatchTowerMark size={28} />
            <span style={{ fontSize: 12, fontWeight: 700, letterSpacing: "0.14em", color: "#FFE17C" }}>
              WATCHTOWER
            </span>
          </div>
          <h2 className="font-display" style={{ fontSize: "clamp(48px, 7vw, 92px)", margin: "0 0 18px", textTransform: "uppercase" }}>
            TRUST IS BUILT.
            <br />
            <span style={{ color: "#FFE17C" }}>SAFETY IS VERIFIED.</span>
          </h2>
          <p style={{ color: "#A5AAA4", fontSize: 16, margin: "0 0 28px" }}>
            AI SHOULD BE SMART. SAFETY SHOULD BE CERTAIN.
          </p>
          <Link to="/dashboard" className="btn">
            Enter WatchTower Console <ArrowRight size={15} />
          </Link>

          <div className="lp-footer-bar">
            <span>WATCHTOWER — AI VOICE AGENT SAFETY &amp; INVARIANT VERIFICATION</span>
            <span style={{ color: "#FFE17C", fontWeight: 700 }}>
              Made by Sarvyagya Prakash
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}
