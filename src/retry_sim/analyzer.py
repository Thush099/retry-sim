"""Policy analysis: expected wait times and worst-case scenarios."""

from __future__ import annotations

import math

from .simulator import RetryPolicy, simulate_retries


def _percentile(sorted_values: list[float], fraction: float) -> float:
    """Return a linearly interpolated percentile from sorted values."""
    position = (len(sorted_values) - 1) * fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return sorted_values[lower]
    weight = position - lower
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * weight


def analyze_policy(
    policy: RetryPolicy, failure_rate: float = 0.5, samples: int = 1000, seed: int = 42
) -> dict:
    """Run many simulations and return aggregate statistics.

    The median and 95th percentile waits use linear interpolation between
    sorted sample values.

    Raises:
        ValueError: if samples is below 1 or failure_rate is outside [0, 1].
    """
    if samples < 1:
        raise ValueError(f"samples must be >= 1, got {samples}")
    if not 0.0 <= failure_rate <= 1.0:
        raise ValueError(f"failure_rate must be between 0 and 1, got {failure_rate}")

    total_waits = []
    total_attempts = []
    successes = 0

    for i in range(samples):
        result = simulate_retries(policy, seed=seed + i, failure_rate=failure_rate)
        total_waits.append(result.total_wait_seconds)
        total_attempts.append(result.total_attempts)
        if result.succeeded:
            successes += 1

    total_waits.sort()
    total_backoff_if_all_fail = sum(
        policy.sleep_for_retry(i) for i in range(1, policy.max_retries + 1)
    )
    return {
        "samples": samples,
        "failure_rate": failure_rate,
        "success_rate": successes / samples,
        "avg_attempts": sum(total_attempts) / samples,
        "avg_wait_seconds": sum(total_waits) / samples,
        "p50_wait_seconds": _percentile(total_waits, 0.50),
        "p95_wait_seconds": _percentile(total_waits, 0.95),
        "max_wait_seconds": total_waits[-1],
        "worst_case_wait": total_backoff_if_all_fail,
        "total_backoff_if_all_fail": total_backoff_if_all_fail,
    }
