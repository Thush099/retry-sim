"""Tests for the retry-sim command line interface."""

import pytest

from retry_sim.cli import main


def test_simulate_failure_pattern_succeeds(capsys):
    assert main(["simulate", "--failures", "1,0"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("SUCCESS")
    assert "Attempt 2: OK" in out


def test_malformed_failure_pattern_is_usage_error(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["simulate", "--failures", "1,x"])
    assert excinfo.value.code == 2
    assert "--failures expects" in capsys.readouterr().err


def test_simulate_covers_full_retry_policy(capsys):
    assert (
        main(["simulate", "--max-retries", "100", "--backoff-factor", "0", "--failures", "1"]) == 0
    )
    out = capsys.readouterr().out
    assert "101 attempt(s), 100 retr(y/ies)" in out


def test_negative_max_retries_is_usage_error(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["simulate", "--max-retries", "-1"])
    assert excinfo.value.code == 2
    assert "max_retries" in capsys.readouterr().err


@pytest.mark.parametrize("factor", ["nan", "inf", "-inf"])
def test_non_finite_backoff_factor_is_usage_error(capsys, factor):
    with pytest.raises(SystemExit) as excinfo:
        main(["simulate", f"--backoff-factor={factor}"])
    assert excinfo.value.code == 2
    assert "backoff_factor" in capsys.readouterr().err


def test_backoff_max_caps_retry_delay(capsys):
    assert (
        main(
            [
                "simulate",
                "--failures",
                "1,1,1,1,1",
                "--max-retries",
                "4",
                "--backoff-factor",
                "1",
                "--backoff-max",
                "3",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "GAVE UP" in out
    assert "retry in 3.0s" in out
    assert "total backoff" in out


def test_negative_backoff_max_is_usage_error(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["simulate", "--backoff-max", "-1"])
    assert excinfo.value.code == 2
    assert "backoff_max" in capsys.readouterr().err


@pytest.mark.parametrize("maximum", ["nan", "inf", "-inf"])
def test_non_finite_backoff_max_is_usage_error(capsys, maximum):
    with pytest.raises(SystemExit) as excinfo:
        main(["simulate", f"--backoff-max={maximum}"])
    assert excinfo.value.code == 2
    assert "backoff_max" in capsys.readouterr().err


def test_out_of_range_failure_rate_is_usage_error(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["analyze", "--failure-rate", "1.5"])
    assert excinfo.value.code == 2
    assert "--failure-rate" in capsys.readouterr().err


def test_zero_samples_is_usage_error(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["analyze", "--samples", "0"])
    assert excinfo.value.code == 2
    assert "--samples" in capsys.readouterr().err
