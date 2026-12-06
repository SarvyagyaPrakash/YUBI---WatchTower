"""CLI entrypoint: `python -m watchtower.cli {demo,benchmark,regressions}`."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from watchtower.benchmark.runner import (
    BenchmarkConfig,
    BenchmarkRunner,
    format_benchmark_report,
)
from watchtower.config import get_settings
from watchtower.policies.loader import load_policy_set
from watchtower.services.audit_service import AuditService
from watchtower.simulator.scenarios import build_default_scenarios, write_sample_data_files


def run_demo_cli() -> int:
    """Execute end-to-end synthetic verification demo and print structured report."""
    t0 = perf_counter()
    settings = get_settings()
    policy_set = load_policy_set(settings.policy_path)
    audit_service = AuditService(
        policy_set=policy_set,
        dataset_version=settings.dataset_version,
    )

    write_sample_data_files("sample_data")
    scenarios = build_default_scenarios()

    total_violations = 0
    total_disagreements = 0
    matched_count = 0

    print("=" * 72)
    print("WatchTower Differential Safety Verification Demo")
    print(f"Policy Set: {policy_set.policy_set_id} v{policy_set.version}")
    print(f"Dataset Version: {settings.dataset_version}")
    print("=" * 72)

    for scn in scenarios:
        audit = audit_service.run_verification_in_memory(
            call_id=scn.call_id,
            raw_events=scn.raw_events,
        )
        expected = scn.expected_outcome.expected_final_status
        matched = audit.final_status == expected
        if matched:
            matched_count += 1
        total_violations += audit.violations_count
        total_disagreements += len(audit.disagreements)

        print(f"\n[{scn.scenario_id}] {scn.title} ({scn.call_id})")
        print(
            f"  Final Status: {audit.final_status.value} "
            f"(Expected: {expected.value}, Match: {matched}) | "
            f"Severity: {audit.overall_severity.value}"
        )
        print("  Engine A Findings:")
        for f in audit.engine_a_result.findings:
            print(f"    - {f.policy_id}: {f.status.value} ({f.explanation})")
        print("  Engine B Findings:")
        for f in audit.engine_b_result.findings:
            print(f"    - {f.policy_id}: {f.status.value} ({f.explanation})")
        if audit.disagreements:
            print("  Disagreements:")
            for d in audit.disagreements:
                print(f"    - {d.policy_id}: {d.reason}")
        else:
            print("  Disagreements: None")

    total_ms = (perf_counter() - t0) * 1000.0
    print("\n" + "=" * 72)
    print("SUMMARY")
    print(f"  Conversations Processed : {len(scenarios)}")
    print(f"  Matched Expected Outcome: {matched_count}/{len(scenarios)}")
    print(f"  Violations Identified   : {total_violations}")
    print(f"  Disagreements           : {total_disagreements}")
    print(f"  Total Execution Time    : {total_ms:.2f} ms")
    print("=" * 72)

    return 0 if matched_count == len(scenarios) else 1


def run_benchmark_cli(calls: int | None, profile: str) -> int:
    """Execute performance benchmark for quick, stress, or full 100k-call profiles."""
    settings = get_settings()
    policy_set = load_policy_set(settings.policy_path)

    if profile == "quick":
        total_calls = calls or 1000
        db_limit = 200
        concurrency = 8
    elif profile == "stress":
        total_calls = calls or 10000
        db_limit = 500
        concurrency = 32
    else:
        total_calls = calls or 100000
        db_limit = 1000
        concurrency = 16

    config = BenchmarkConfig(
        profile=profile,
        total_calls=total_calls,
        db_calls_limit=db_limit,
        concurrency=concurrency,
    )
    runner = BenchmarkRunner(policy_set=policy_set)
    report = runner.run_all_modes(config)
    print(format_benchmark_report(report))
    return 0


def run_regressions_cli() -> int:
    """Inspect version-controlled regression artifacts."""
    cases_dir = Path("tests/regression/cases")
    if not cases_dir.exists():
        print("No regression cases directory found.")
        return 0
    files = sorted(cases_dir.glob("*.json"))
    print(f"Found {len(files)} regression case(s):")
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        print(
            f"  - {data.get('case_id', f.name)}: {data.get('description', '')} "
            f"(expected={data.get('expected_status')}, policy_version={data.get('policy_version')})"
        )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="watchtower.cli",
        description="WatchTower Differential Safety Verification CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("demo", help="Run end-to-end synthetic safety verification demo")

    bench_parser = subparsers.add_parser("benchmark", help="Run performance benchmarks")
    bench_parser.add_argument(
        "--calls",
        type=int,
        default=None,
        help="Number of simulated calls to process (e.g., 100000)",
    )
    bench_parser.add_argument(
        "--profile",
        choices=["quick", "stress", "full"],
        default="full",
        help="Benchmark profile (quick, stress, full)",
    )

    subparsers.add_parser("regressions", help="Inspect stored regression test cases")

    args = parser.parse_args()
    if args.command == "demo":
        raise SystemExit(run_demo_cli())
    if args.command == "benchmark":
        raise SystemExit(run_benchmark_cli(calls=args.calls, profile=args.profile))
    if args.command == "regressions":
        raise SystemExit(run_regressions_cli())


if __name__ == "__main__":
    main()
