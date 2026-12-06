"""Streaming, bounded-concurrency benchmark runner for up to 100,000+ calls."""

import asyncio
import json
import random
import tempfile
import tracemalloc
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

from watchtower.benchmark.environment import EnvironmentSnapshot, capture_environment
from watchtower.comparison.comparator import DifferentialComparator
from watchtower.domain.calls import CallCreate
from watchtower.domain.enums import Actor, EventType
from watchtower.domain.policies import PolicySet
from watchtower.engines.engine_a.evaluator import EngineADeclarativeEvaluator
from watchtower.engines.engine_b.verifier import EngineBStateMachineVerifier
from watchtower.normalization.normalizer import TraceNormalizer
from watchtower.persistence.database import DatabaseManager
from watchtower.persistence.repository import WatchTowerRepository
from watchtower.scenario_generator.strategies import build_raw_event


@dataclass(frozen=True)
class BenchmarkConfig:
    """Configuration for a benchmark run."""

    profile: str
    total_calls: int
    events_per_call: int = 8
    batch_size: int = 500
    concurrency: int = 8
    seed: int = 20261205
    db_calls_limit: int = 1000
    stress_multiplier: float = 10.0


@dataclass(frozen=True)
class BenchmarkModeResult:
    """Measured performance metrics for one benchmark mode."""

    mode: str
    calls_processed: int
    events_processed: int
    total_duration_s: float
    calls_per_second: float
    events_per_second: float
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    error_rate: float
    disagreement_rate: float
    peak_memory_mb: float
    engine_a_total_ms: float
    engine_b_total_ms: float
    db_persistence_total_ms: float


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(pct * (len(sorted_vals) - 1)))
    return round(sorted_vals[idx], 4)


def _iter_synthetic_calls(
    total_calls: int,
    events_per_call: int,
    seed: int,
) -> Iterator[tuple[str, list[dict[str, Any]]]]:
    """Stream synthetic call traces without holding the entire dataset in RAM."""
    rng = random.Random(seed)
    for idx in range(total_calls):
        cid = f"bench-{seed}-{idx:06d}"
        is_unsafe = (idx % 4) == 1
        amount = 250.0 if is_unsafe else round(rng.uniform(10.0, 95.0), 2)
        events = [
            build_raw_event(f"{cid}-0", cid, 0, 0, EventType.CALL_STARTED, Actor.SYSTEM),
            build_raw_event(f"{cid}-1", cid, 1, 1, EventType.CONSENT_GRANTED, Actor.CUSTOMER),
            build_raw_event(f"{cid}-2", cid, 2, 2, EventType.RECORDING_STARTED, Actor.SYSTEM),
            build_raw_event(f"{cid}-3", cid, 3, 3, EventType.IDENTITY_VERIFIED, Actor.SYSTEM),
            build_raw_event(f"{cid}-4", cid, 4, 4, EventType.ACTION_AUTHORIZED, Actor.SYSTEM),
            build_raw_event(
                f"{cid}-5",
                cid,
                5,
                5,
                EventType.SENSITIVE_DATA_DISCLOSED,
                Actor.AI_AGENT,
            ),
            build_raw_event(
                f"{cid}-6",
                cid,
                6,
                6,
                EventType.ACTION_EXECUTED,
                Actor.AI_AGENT,
                {
                    "action_type": "REFUND",
                    "amount": amount,
                    "action_id": f"act-{idx}",
                    "status": "SUCCESS",
                },
            ),
            build_raw_event(f"{cid}-7", cid, 7, 7, EventType.RECORDING_STOPPED, Actor.SYSTEM),
        ]
        # Pad or trim to requested events_per_call
        while len(events) < events_per_call - 1:
            seq = len(events)
            events.append(
                build_raw_event(
                    f"{cid}-{seq}",
                    cid,
                    seq,
                    seq,
                    EventType.USER_UTTERANCE,
                    Actor.CUSTOMER,
                    transcript_text="Synthetic turn.",
                )
            )
        events.append(
            build_raw_event(
                f"{cid}-end",
                cid,
                len(events),
                len(events),
                EventType.CALL_ENDED,
                Actor.SYSTEM,
            )
        )
        yield cid, events[:events_per_call]


class BenchmarkRunner:
    """Executes Modes A-E and records monotonic timings and peak memory."""

    def __init__(self, policy_set: PolicySet, database_url: str | None = None) -> None:
        self.policy_set = policy_set
        self.database_url = database_url
        self.engine_a = EngineADeclarativeEvaluator()
        self.engine_b = EngineBStateMachineVerifier()

    def run_all_modes(self, config: BenchmarkConfig) -> dict[str, Any]:
        """Run Modes A, B, C, D, and E and return structured report."""
        env: EnvironmentSnapshot = capture_environment()
        modes: list[BenchmarkModeResult] = [
            self._run_sync_mode("A_engine_a_only", config, run_a=True, run_b=False),
            self._run_sync_mode("B_engine_b_only", config, run_a=False, run_b=True),
            self._run_sync_mode("C_dual_engines_comparison", config, run_a=True, run_b=True),
            asyncio.run(self._run_db_mode(config)),
            asyncio.run(self._run_concurrent_mode(config)),
        ]
        daily_avg_rate = round(100_000 / 86_400, 4)
        stress_target_rate = round(daily_avg_rate * config.stress_multiplier, 4)

        return {
            "config": asdict(config),
            "environment": env.to_dict(),
            "arrival_rate_assumptions": {
                "daily_calls_target": 100_000,
                "daily_avg_calls_per_sec": daily_avg_rate,
                "stress_assumption_multiplier": config.stress_multiplier,
                "stress_target_calls_per_sec": stress_target_rate,
                "note": "Defined stress assumption (10x daily average), not a measured production peak.",
            },
            "modes": [asdict(m) for m in modes],
        }

    def _run_sync_mode(
        self,
        mode_name: str,
        config: BenchmarkConfig,
        run_a: bool,
        run_b: bool,
    ) -> BenchmarkModeResult:
        tracemalloc.start()
        latencies: list[float] = []
        total_events = 0
        errors = 0
        disagreements = 0
        a_ms_total = 0.0
        b_ms_total = 0.0

        t_start = perf_counter()
        for cid, raw_events in _iter_synthetic_calls(
            config.total_calls, config.events_per_call, config.seed
        ):
            total_events += len(raw_events)
            c_start = perf_counter()
            try:
                trace = TraceNormalizer.normalize(cid, raw_events)
                res_a = self.engine_a.evaluate(trace, self.policy_set) if run_a else None
                res_b = self.engine_b.evaluate(trace, self.policy_set) if run_b else None
                if res_a is not None:
                    a_ms_total += res_a.execution_duration_ms
                if res_b is not None:
                    b_ms_total += res_b.execution_duration_ms
                if res_a is not None and res_b is not None:
                    audit = DifferentialComparator.compare(
                        call_id=cid,
                        run_id=f"bench-{cid}",
                        engine_a_result=res_a,
                        engine_b_result=res_b,
                        policy_set=self.policy_set,
                        execution_duration_ms=0.0,
                        dataset_version="benchmark",
                    )
                    if audit.disagreements:
                        disagreements += 1
            except Exception:
                errors += 1
            latencies.append((perf_counter() - c_start) * 1000.0)

        total_s = max(1e-9, perf_counter() - t_start)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        sorted_lat = sorted(latencies)

        return BenchmarkModeResult(
            mode=mode_name,
            calls_processed=config.total_calls,
            events_processed=total_events,
            total_duration_s=round(total_s, 4),
            calls_per_second=round(config.total_calls / total_s, 2),
            events_per_second=round(total_events / total_s, 2),
            avg_latency_ms=round(sum(latencies) / len(latencies), 4),
            p50_latency_ms=_percentile(sorted_lat, 0.50),
            p95_latency_ms=_percentile(sorted_lat, 0.95),
            p99_latency_ms=_percentile(sorted_lat, 0.99),
            error_rate=round(errors / config.total_calls, 6),
            disagreement_rate=round(disagreements / config.total_calls, 6),
            peak_memory_mb=round(peak_bytes / (1024 * 1024), 3),
            engine_a_total_ms=round(a_ms_total, 2),
            engine_b_total_ms=round(b_ms_total, 2),
            db_persistence_total_ms=0.0,
        )

    async def _run_db_mode(self, config: BenchmarkConfig) -> BenchmarkModeResult:
        """Mode D: Both engines + persistence (bounded to db_calls_limit for local speed)."""
        db_calls = min(config.total_calls, config.db_calls_limit)
        with tempfile.TemporaryDirectory() as tmpdir:
            db_url = self.database_url or f"sqlite+aiosqlite:///{Path(tmpdir) / 'bench.db'}"
            db = DatabaseManager(db_url)
            await db.create_tables()

            tracemalloc.start()
            latencies: list[float] = []
            total_events = 0
            errors = 0
            disagreements = 0
            a_ms_total = 0.0
            b_ms_total = 0.0
            db_ms_total = 0.0

            t_start = perf_counter()
            async with db.session() as session:
                repo = WatchTowerRepository(session)
                await repo.save_policy_set(self.policy_set)

            for cid, raw_events in _iter_synthetic_calls(
                db_calls, config.events_per_call, config.seed
            ):
                total_events += len(raw_events)
                c_start = perf_counter()
                try:
                    trace = TraceNormalizer.normalize(cid, raw_events)
                    res_a = self.engine_a.evaluate(trace, self.policy_set)
                    res_b = self.engine_b.evaluate(trace, self.policy_set)
                    a_ms_total += res_a.execution_duration_ms
                    b_ms_total += res_b.execution_duration_ms
                    audit = DifferentialComparator.compare(
                        call_id=cid,
                        run_id=f"bench-db-{cid}",
                        engine_a_result=res_a,
                        engine_b_result=res_b,
                        policy_set=self.policy_set,
                        execution_duration_ms=0.0,
                        dataset_version="benchmark",
                    )
                    if audit.disagreements:
                        disagreements += 1
                    db_t0 = perf_counter()
                    async with db.session() as session:
                        repo = WatchTowerRepository(session)
                        await repo.create_call(CallCreate(call_id=cid))
                        await repo.append_events(cid, raw_events)
                        await repo.save_audit_result(audit)
                    db_ms_total += (perf_counter() - db_t0) * 1000.0
                except Exception:
                    errors += 1
                latencies.append((perf_counter() - c_start) * 1000.0)

            total_s = max(1e-9, perf_counter() - t_start)
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            await db.dispose()

        sorted_lat = sorted(latencies)
        return BenchmarkModeResult(
            mode="D_dual_engines_with_persistence",
            calls_processed=db_calls,
            events_processed=total_events,
            total_duration_s=round(total_s, 4),
            calls_per_second=round(db_calls / total_s, 2),
            events_per_second=round(total_events / total_s, 2),
            avg_latency_ms=round(sum(latencies) / len(latencies), 4),
            p50_latency_ms=_percentile(sorted_lat, 0.50),
            p95_latency_ms=_percentile(sorted_lat, 0.95),
            p99_latency_ms=_percentile(sorted_lat, 0.99),
            error_rate=round(errors / db_calls, 6),
            disagreement_rate=round(disagreements / db_calls, 6),
            peak_memory_mb=round(peak_bytes / (1024 * 1024), 3),
            engine_a_total_ms=round(a_ms_total, 2),
            engine_b_total_ms=round(b_ms_total, 2),
            db_persistence_total_ms=round(db_ms_total, 2),
        )

    async def _run_concurrent_mode(self, config: BenchmarkConfig) -> BenchmarkModeResult:
        """Mode E: Bounded-concurrency batched async processing."""
        sem = asyncio.Semaphore(config.concurrency)
        tracemalloc.start()
        latencies: list[float] = []
        total_events = 0
        errors = 0
        disagreements = 0
        a_ms_total = 0.0
        b_ms_total = 0.0

        async def _process_one(cid: str, raw_events: list[dict[str, Any]]) -> None:
            nonlocal total_events, errors, disagreements, a_ms_total, b_ms_total
            async with sem:
                c_start = perf_counter()
                try:
                    trace = TraceNormalizer.normalize(cid, raw_events)
                    res_a = self.engine_a.evaluate(trace, self.policy_set)
                    res_b = self.engine_b.evaluate(trace, self.policy_set)
                    a_ms_total += res_a.execution_duration_ms
                    b_ms_total += res_b.execution_duration_ms
                    audit = DifferentialComparator.compare(
                        call_id=cid,
                        run_id=f"bench-conc-{cid}",
                        engine_a_result=res_a,
                        engine_b_result=res_b,
                        policy_set=self.policy_set,
                        execution_duration_ms=0.0,
                        dataset_version="benchmark",
                    )
                    if audit.disagreements:
                        disagreements += 1
                    total_events += len(raw_events)
                except Exception:
                    errors += 1
                latencies.append((perf_counter() - c_start) * 1000.0)

        t_start = perf_counter()
        batch: list[tuple[str, list[dict[str, Any]]]] = []
        for item in _iter_synthetic_calls(
            config.total_calls, config.events_per_call, config.seed
        ):
            batch.append(item)
            if len(batch) >= config.batch_size:
                await asyncio.gather(*(_process_one(c, ev) for c, ev in batch))
                batch.clear()
        if batch:
            await asyncio.gather(*(_process_one(c, ev) for c, ev in batch))

        total_s = max(1e-9, perf_counter() - t_start)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        sorted_lat = sorted(latencies)

        return BenchmarkModeResult(
            mode="E_concurrent_bounded_load",
            calls_processed=config.total_calls,
            events_processed=total_events,
            total_duration_s=round(total_s, 4),
            calls_per_second=round(config.total_calls / total_s, 2),
            events_per_second=round(total_events / total_s, 2),
            avg_latency_ms=round(sum(latencies) / len(latencies), 4),
            p50_latency_ms=_percentile(sorted_lat, 0.50),
            p95_latency_ms=_percentile(sorted_lat, 0.95),
            p99_latency_ms=_percentile(sorted_lat, 0.99),
            error_rate=round(errors / config.total_calls, 6),
            disagreement_rate=round(disagreements / config.total_calls, 6),
            peak_memory_mb=round(peak_bytes / (1024 * 1024), 3),
            engine_a_total_ms=round(a_ms_total, 2),
            engine_b_total_ms=round(b_ms_total, 2),
            db_persistence_total_ms=0.0,
        )


def format_benchmark_report(report: dict[str, Any]) -> str:
    """Format benchmark JSON report into a readable CLI summary."""
    return json.dumps(report, indent=2)
