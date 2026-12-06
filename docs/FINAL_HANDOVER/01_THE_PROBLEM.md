# 01 — The Problem: Why WatchTower Exists

## What Are Autonomous AI Voice Agents?
An autonomous AI voice agent is a software system that answers customer phone calls, understands spoken requests, looks up account data, and executes actions (such as issuing refunds or starting call recordings) without a human on the line.

## What Happens at 100,000 Daily Calls?
When a financial or support organization handles **100,000 calls per day** (~1.16 calls/second average, ~11.6 calls/second under a 10x stress assumption), even a 0.1% safety failure rate means **100 serious incidents every single day**:
- Disclosing a customer's sensitive data before verifying their identity (`INV-001`).
- Recording a call without consent or continuing after consent is revoked (`INV-002`).
- Issuing a \$250 refund above the \$100 autonomous limit without human approval (`INV-003`).
- Executing the same refund twice due to a network retry (`INV-004`).
- Ignoring a customer's request to speak to a human (`INV-005`).

## Voice Agent vs. Safety Verification Framework
**WatchTower is NOT a voice chatbot.** Building a voice agent means generating responses. Building **WatchTower** means building an **independent auditing & verification platform** that:
1. Consumes structured telemetry events emitted by any voice agent.
2. Normalizes and checks event ordering and integrity.
3. Runs **two independent safety engines** (Engine A and Engine B) on the same trace.
4. Flags disagreements for human review and measures both engines against an independent oracle.

## What WatchTower Solves vs. Does Not Solve
- **Solves**: Deterministic, reproducible, offline-capable invariant verification over structured events and transcript annotations; out-of-order/duplicate event handling; adversarial/property-based/metamorphic testing; human-in-the-loop disagreement resolution.
- **Does Not Solve**: General natural-language understanding on unannotated raw audio or free text (see `11_KNOWN_LIMITATIONS.md`).
