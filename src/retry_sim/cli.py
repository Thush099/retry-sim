"""CLI for retry-sim."""
from __future__ import annotations

import argparse
import json
import sys
from .simulator import RetryPolicy, simulate_retries
from .analyzer import analyze_policy


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="retry-sim",
        description="Simulate HTTP retry/backoff policies to see exactly how they behave under failure.",
    )
    sub = parser.add_subparsers(dest="command")

    # simulate command
    sim = sub.add_parser("simulate", help="Run a single simulation")
    sim.add_argument("--max-retries", type=int, default=3)
    sim.add_argument("--backoff-factor", type=float, default=0.5)
    sim.add_argument("--failure-rate", type=float, default=0.5)
    sim.add_argument("--seed", type=int, default=None)
    sim.add_argument("--failures", type=str, default=None,
                     help="Explicit failure pattern, e.g. '1,1,0' (1=fail, 0=succeed)")
    sim.add_argument("--json", action="store_true", dest="json_out")

    # analyze command
    ana = sub.add_parser("analyze", help="Run many simulations and show statistics")
    ana.add_argument("--max-retries", type=int, default=3)
    ana.add_argument("--backoff-factor", type=float, default=0.5)
    ana.add_argument("--failure-rate", type=float, default=0.5)
    ana.add_argument("--samples", type=int, default=1000)
    ana.add_argument("--seed", type=int, default=42)
    ana.add_argument("--json", action="store_true", dest="json_out")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    policy = RetryPolicy(
        max_retries=args.max_retries,
        backoff_factor=args.backoff_factor,
    )

    if args.command == "simulate":
        failure_sequence = None
        if args.failures:
            failure_sequence = [bool(int(x.strip())) for x in args.failures.split(",")]

        result = simulate_retries(
            policy,
            failure_sequence=failure_sequence,
            seed=args.seed,
            failure_rate=args.failure_rate,
        )

        if args.json_out:
            print(json.dumps({
                "summary": result.summary(),
                "total_attempts": result.total_attempts,
                "retries_used": result.retries_used,
                "total_wait_seconds": result.total_wait_seconds,
                "succeeded": result.succeeded,
                "attempt_log": result.attempt_log,
            }, indent=2))
        else:
            print(result.summary())
            for entry in result.attempt_log:
                if entry["failed"]:
                    if entry.get("will_retry"):
                        print(f"  Attempt {entry['attempt']}: FAILED → retry in {entry['backoff_after']:.1f}s")
                    else:
                        print(f"  Attempt {entry['attempt']}: FAILED → giving up")
                else:
                    print(f"  Attempt {entry['attempt']}: OK")

    elif args.command == "analyze":
        stats = analyze_policy(policy, failure_rate=args.failure_rate, samples=args.samples, seed=args.seed)
        if args.json_out:
            print(json.dumps(stats, indent=2))
        else:
            print(f"Policy: max_retries={policy.max_retries}, backoff_factor={policy.backoff_factor}")
            print(f"Simulated {stats['samples']} requests (failure_rate={stats['failure_rate']:.0%})")
            print(f"  Success rate:    {stats['success_rate']:.1%}")
            print(f"  Avg attempts:    {stats['avg_attempts']:.1f}")
            print(f"  Avg wait:        {stats['avg_wait_seconds']:.2f}s")
            print(f"  Median wait:     {stats['p50_wait_seconds']:.2f}s")
            print(f"  95th pct wait:   {stats['p95_wait_seconds']:.2f}s")
            print(f"  Max wait:        {stats['max_wait_seconds']:.2f}s")
            print(f"  All-fail total:  {stats['total_backoff_if_all_fail']:.2f}s")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
