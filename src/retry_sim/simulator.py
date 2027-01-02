"""Core retry simulation logic."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

DEFAULT_BACKOFF_MAX = 120.0


def format_seconds(seconds: float) -> str:
    """Format to millisecond precision, keeping one decimal for round values.

    Small backoff factors give delays like 0.04s, which one decimal would show as 0.0s.
    """
    whole, fraction = f"{seconds:.3f}".split(".")
    return f"{whole}.{fraction.rstrip('0') or '0'}s"


@dataclass
class RetryPolicy:
    """Describes a retry configuration (compatible with urllib3/requests semantics)."""

    max_retries: int = 3
    backoff_factor: float = 0.5
    status_forcelist: tuple = (429, 500, 502, 503, 504)
    raise_on_status: bool = True
    backoff_max: float = DEFAULT_BACKOFF_MAX

    def __post_init__(self) -> None:
        if self.max_retries < 0:
            raise ValueError(f"max_retries must be >= 0, got {self.max_retries}")
        if self.backoff_factor < 0:
            raise ValueError(f"backoff_factor must be >= 0, got {self.backoff_factor}")
        if not math.isfinite(self.backoff_factor):
            raise ValueError(f"backoff_factor must be finite, got {self.backoff_factor}")
        if self.backoff_max < 0:
            raise ValueError(f"backoff_max must be >= 0, got {self.backoff_max}")
        if not math.isfinite(self.backoff_max):
            raise ValueError(f"backoff_max must be finite, got {self.backoff_max}")

    def sleep_for_retry(self, retry_number: int) -> float:
        """Return the backoff sleep time in seconds before retry `retry_number` (1-indexed).

        Mirrors urllib3's ``Retry.get_backoff_time()``: nothing is slept before the
        first retry (one error is not enough to back off), then the delay doubles
        from ``backoff_factor * 2`` per further retry, capped at ``backoff_max``
        (120 seconds by default, like urllib3).
        """
        if retry_number <= 1:
            return 0.0
        try:
            backoff = math.ldexp(self.backoff_factor, retry_number - 1)
        except OverflowError:
            backoff = math.inf if self.backoff_factor > 0 else 0.0
        return min(self.backoff_max, backoff)


@dataclass
class SimulationResult:
    policy: RetryPolicy
    total_attempts: int
    total_wait_seconds: float
    succeeded: bool
    attempt_log: list = field(default_factory=list)
    failure_sequence: list = field(default_factory=list)

    @property
    def retries_used(self) -> int:
        return max(0, self.total_attempts - 1)

    def summary(self) -> str:
        status = "SUCCESS" if self.succeeded else "GAVE UP"
        return (
            f"{status} — {self.total_attempts} attempt(s), "
            f"{self.retries_used} retr(y/ies), "
            f"{format_seconds(self.total_wait_seconds)} total backoff"
        )


def simulate_retries(
    policy: RetryPolicy,
    failure_sequence: list[bool] | None = None,
    seed: int | None = None,
    failure_rate: float = 0.5,
    max_simulation_steps: int | None = None,
) -> SimulationResult:
    """
    Simulate retry behavior.

    Args:
        policy: The retry policy to test.
        failure_sequence: Explicit list of booleans (True = request fails). When shorter
            than needed, the last value repeats. If None, uses `failure_rate` with `seed`.
        seed: Random seed for reproducible simulations.
        failure_rate: Probability of failure per attempt (when failure_sequence is None).
        max_simulation_steps: Optional safety cap on total attempts. Defaults to
            `max_retries + 1`, so the whole policy is simulated.

    Returns:
        SimulationResult with attempt log and timing.

    Raises:
        ValueError: if the failure sequence is empty, the failure rate is outside
            [0, 1], or max_simulation_steps is below 1.
    """
    if failure_sequence is not None and len(failure_sequence) == 0:
        raise ValueError("failure_sequence must contain at least one value")
    if not 0.0 <= failure_rate <= 1.0:
        raise ValueError(f"failure_rate must be between 0 and 1, got {failure_rate}")
    if max_simulation_steps is None:
        max_simulation_steps = policy.max_retries + 1
    elif max_simulation_steps < 1:
        raise ValueError(f"max_simulation_steps must be >= 1, got {max_simulation_steps}")

    rng = random.Random(seed)
    attempts = []
    total_wait = 0.0
    succeeded = False
    failure_log = []

    for attempt_num in range(1, min(policy.max_retries + 1, max_simulation_steps) + 1):
        # Determine if this attempt fails
        if failure_sequence is not None:
            idx = min(attempt_num - 1, len(failure_sequence) - 1)
            failed = failure_sequence[idx]
        else:
            failed = rng.random() < failure_rate

        failure_log.append(failed)

        if not failed:
            succeeded = True
            attempts.append(
                {
                    "attempt": attempt_num,
                    "failed": False,
                    "backoff_before": total_wait,
                }
            )
            break

        # Failed — decide whether to retry. A retry only happens if the policy
        # allows it AND the safety cap leaves room for another attempt.
        will_retry = attempt_num <= policy.max_retries and attempt_num < max_simulation_steps
        backoff = policy.sleep_for_retry(attempt_num) if will_retry else 0.0
        attempts.append(
            {
                "attempt": attempt_num,
                "failed": True,
                "will_retry": will_retry,
                "backoff_after": backoff,
                "cumulative_wait": total_wait + backoff,
            }
        )
        if will_retry:
            total_wait += backoff
        else:
            break

    return SimulationResult(
        policy=policy,
        total_attempts=len(attempts),
        total_wait_seconds=total_wait,
        succeeded=succeeded,
        attempt_log=attempts,
        failure_sequence=failure_log,
    )
