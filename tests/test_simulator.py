"""Tests for retry-sim simulator."""
import pytest
from retry_sim import RetryPolicy, simulate_retries, analyze_policy


class TestRetryPolicy:
    def test_backoff_exponential(self):
        p = RetryPolicy(backoff_factor=0.5)
        assert p.sleep_for_retry(1) == 0.0  # urllib3 does not sleep before retry 1
        assert p.sleep_for_retry(2) == 1.0
        assert p.sleep_for_retry(3) == 2.0

    def test_matches_urllib3_backoff_schedule(self):
        """Pin the schedule to urllib3, which this tool claims to reproduce."""
        urllib3_retry = pytest.importorskip("urllib3.util.retry")
        retry = urllib3_retry.Retry(total=3, backoff_factor=0.5)
        p = RetryPolicy(max_retries=3, backoff_factor=0.5)
        for retry_number in (1, 2, 3):
            # urllib3 records the error first, then sleeps get_backoff_time()
            retry = retry.increment(method="GET", url="/x", error=Exception("boom"))
            assert p.sleep_for_retry(retry_number) == retry.get_backoff_time()

    def test_backoff_zero_factor(self):
        p = RetryPolicy(backoff_factor=0)
        assert p.sleep_for_retry(1) == 0
        assert p.sleep_for_retry(2) == 0

    def test_backoff_large_factor(self):
        p = RetryPolicy(backoff_factor=2.0)
        assert p.sleep_for_retry(1) == 0.0
        assert p.sleep_for_retry(2) == 4.0
        assert p.sleep_for_retry(3) == 8.0

    def test_backoff_capped_at_urllib3_default(self):
        p = RetryPolicy(backoff_factor=1.0)
        assert p.sleep_for_retry(7) == 64.0
        assert p.sleep_for_retry(8) == 120.0
        assert p.sleep_for_retry(100) == 120.0

    def test_custom_backoff_max(self):
        p = RetryPolicy(backoff_factor=1.0, backoff_max=5.0)
        assert p.sleep_for_retry(2) == 2.0
        assert p.sleep_for_retry(3) == 4.0
        assert p.sleep_for_retry(4) == 5.0

    def test_zero_backoff_max(self):
        p = RetryPolicy(backoff_factor=1.0, backoff_max=0.0)
        assert p.sleep_for_retry(2) == 0.0

    def test_existing_positional_arguments_still_work(self):
        p = RetryPolicy(3, 0.5, (500,), True)
        assert p.status_forcelist == (500,)
        assert p.backoff_max == 120.0


class TestSimulateRetries:
    def test_immediate_success(self):
        p = RetryPolicy(max_retries=3)
        r = simulate_retries(p, failure_sequence=[False])
        assert r.succeeded
        assert r.total_attempts == 1
        assert r.total_wait_seconds == 0

    def test_fail_then_succeed(self):
        p = RetryPolicy(max_retries=3, backoff_factor=0.5)
        r = simulate_retries(p, failure_sequence=[True, False])
        assert r.succeeded
        assert r.total_attempts == 2
        assert r.total_wait_seconds == pytest.approx(0.0)

    def test_all_fail(self):
        p = RetryPolicy(max_retries=3, backoff_factor=0.5)
        r = simulate_retries(p, failure_sequence=[True, True, True, True, True])
        assert not r.succeeded
        assert r.total_attempts == 4  # 1 initial + 3 retries
        # urllib3 backoff: 0.0 + 1.0 + 2.0 = 3.0
        assert r.total_wait_seconds == pytest.approx(3.0)

    def test_high_retry_backoff_uses_default_cap(self):
        p = RetryPolicy(max_retries=8, backoff_factor=1.0)
        r = simulate_retries(p, failure_sequence=[True])
        # 0 + 2 + 4 + 8 + 16 + 32 + 64 + 120 (capped)
        assert r.total_wait_seconds == pytest.approx(246.0)

    def test_success_first_try_no_backoff(self):
        p = RetryPolicy(max_retries=5, backoff_factor=1.0)
        r = simulate_retries(p, failure_sequence=[False, True, True])
        assert r.succeeded
        assert r.total_wait_seconds == 0

    def test_default_simulation_covers_full_policy(self):
        # The old default safety cap stopped at 100 attempts, silently dropping
        # the final retry of a 100-retry policy.
        p = RetryPolicy(max_retries=100, backoff_factor=0)
        r = simulate_retries(p, failure_sequence=[True])
        assert r.total_attempts == 101
        assert r.retries_used == 100
        assert r.total_wait_seconds == 0

    def test_zero_max_retries(self):
        p = RetryPolicy(max_retries=0)
        r = simulate_retries(p, failure_sequence=[True])
        assert not r.succeeded
        assert r.total_attempts == 1

    def test_reproducible_with_seed(self):
        p = RetryPolicy(max_retries=5)
        r1 = simulate_retries(p, seed=42, failure_rate=0.5)
        r2 = simulate_retries(p, seed=42, failure_rate=0.5)
        assert r1.total_attempts == r2.total_attempts
        assert r1.succeeded == r2.succeeded

    def test_attempt_log_structure(self):
        p = RetryPolicy(max_retries=2, backoff_factor=0.5)
        r = simulate_retries(p, failure_sequence=[True, True, False])
        assert len(r.attempt_log) == 3
        assert r.attempt_log[0]["failed"] == True
        assert r.attempt_log[0]["will_retry"] == True
        assert r.attempt_log[2]["failed"] == False


class TestAnalyzePolicy:
    def test_analyze_returns_stats(self):
        p = RetryPolicy(max_retries=3, backoff_factor=0.5)
        stats = analyze_policy(p, failure_rate=0.5, samples=100, seed=42)
        assert 0 <= stats["success_rate"] <= 1
        assert stats["avg_wait_seconds"] >= 0
        assert stats["p50_wait_seconds"] >= 0
        assert stats["p95_wait_seconds"] >= stats["p50_wait_seconds"]

    def test_analyze_zero_failure_rate(self):
        p = RetryPolicy(max_retries=3)
        stats = analyze_policy(p, failure_rate=0.0, samples=100, seed=42)
        assert stats["success_rate"] == 1.0
        assert stats["avg_wait_seconds"] == 0

    def test_median_and_p95_use_interpolated_order_statistics(self):
        # Seeds 3 and 4 produce waits [0.0, 1.0] for this policy.
        p = RetryPolicy(max_retries=2, backoff_factor=0.5)
        stats = analyze_policy(p, failure_rate=0.5, samples=2, seed=3)
        assert stats["p50_wait_seconds"] == pytest.approx(0.5)
        assert stats["p95_wait_seconds"] == pytest.approx(0.95)

    def test_analyze_covers_policies_longer_than_old_simulation_cap(self):
        p = RetryPolicy(max_retries=100, backoff_factor=0)
        stats = analyze_policy(p, failure_rate=1.0, samples=1)
        assert stats["avg_attempts"] == 101

    def test_analyze_full_failure_rate(self):
        p = RetryPolicy(max_retries=2, backoff_factor=0.5)
        stats = analyze_policy(p, failure_rate=1.0, samples=100, seed=42)
        assert stats["success_rate"] == 0.0
        assert stats["total_backoff_if_all_fail"] == pytest.approx(0.0 + 1.0)
        assert stats["worst_case_wait"] == pytest.approx(1.0)
        assert stats["worst_case_wait"] == pytest.approx(stats["max_wait_seconds"])


class TestValidation:
    def test_negative_max_retries_rejected(self):
        with pytest.raises(ValueError, match="max_retries"):
            RetryPolicy(max_retries=-1)

    def test_negative_backoff_factor_rejected(self):
        with pytest.raises(ValueError, match="backoff_factor"):
            RetryPolicy(backoff_factor=-0.1)

    @pytest.mark.parametrize("factor", [float("nan"), float("inf"), float("-inf")])
    def test_non_finite_backoff_factor_rejected(self, factor):
        with pytest.raises(ValueError, match="backoff_factor"):
            RetryPolicy(backoff_factor=factor)

    def test_negative_backoff_max_rejected(self):
        with pytest.raises(ValueError, match="backoff_max"):
            RetryPolicy(backoff_max=-0.1)

    @pytest.mark.parametrize("maximum", [float("nan"), float("inf"), float("-inf")])
    def test_non_finite_backoff_max_rejected(self, maximum):
        with pytest.raises(ValueError, match="backoff_max"):
            RetryPolicy(backoff_max=maximum)

    def test_empty_failure_sequence_rejected(self):
        with pytest.raises(ValueError, match="failure_sequence"):
            simulate_retries(RetryPolicy(), failure_sequence=[])

    @pytest.mark.parametrize("rate", [-0.1, 1.1])
    def test_failure_rate_out_of_range_rejected(self, rate):
        with pytest.raises(ValueError, match="failure_rate"):
            simulate_retries(RetryPolicy(), failure_rate=rate)

    def test_zero_samples_rejected(self):
        with pytest.raises(ValueError, match="samples"):
            analyze_policy(RetryPolicy(), samples=0)

    def test_step_cap_does_not_charge_unused_backoff(self):
        p = RetryPolicy(max_retries=5, backoff_factor=0.5)
        r = simulate_retries(p, failure_sequence=[True] * 10, max_simulation_steps=3)
        assert r.total_attempts == 3
        assert r.attempt_log[-1]["will_retry"] is False
        assert r.attempt_log[-1]["backoff_after"] == 0.0
        # only the two retries that actually ran are charged: 0.0 + 1.0
        assert r.total_wait_seconds == pytest.approx(1.0)
