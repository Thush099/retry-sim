# retry-sim

See what an HTTP retry policy will do to your users and your backend before you ship it, for anyone tuning `requests` or `urllib3` retries.

[![CI](https://github.com/Thush099/retry-sim/actions/workflows/ci.yml/badge.svg)](https://github.com/Thush099/retry-sim/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![retry-sim stepping through a request that fails four times and then succeeds after 7 seconds of backoff, followed by statistics for 1000 simulated requests at a 90% failure rate](docs/demo.svg)

## Why

`max_retries=8` looks like a small change in a diff. During an outage it is a large one. These rows come from `retry-sim analyze` with the default `backoff_factor=0.5`, 1000 simulated requests each, at a 90% failure rate:

| `--max-retries` | Requests that succeed | Average attempts per request | 95th percentile wait |
|---:|---:|---:|---:|
| 3 | 35.9% | 3.4 | 3 s |
| 5 | 49.0% | 4.6 | 15 s |
| 8 | 64.6% | 6.0 | 127 s |

Going from 3 to 8 retries rescues more requests, but it sends the struggling server nearly twice the traffic and leaves the slowest callers waiting two minutes. You could find this out with a mock server and real sleeps. `retry-sim` only does the arithmetic, so nothing actually waits.

## Quick start

```bash
git clone https://github.com/Thush099/retry-sim.git
cd retry-sim
python3 -m venv .venv && source .venv/bin/activate
pip install .
retry-sim analyze --max-retries 8 --failure-rate 0.9
```

To use it in another project, install straight from GitHub (it is not on PyPI):

```bash
pip install "retry-sim @ git+https://github.com/Thush099/retry-sim.git"
```

## Two commands

**`simulate`** walks through one request. Spell out which attempts fail (`1`) and succeed (`0`); the last value repeats if the policy needs more.

```console
$ retry-sim simulate --failures 1,1,0 --backoff-factor 0.5
SUCCESS — 3 attempt(s), 2 retr(y/ies), 1.0s total backoff
  Attempt 1: FAILED → retry in 0.0s
  Attempt 2: FAILED → retry in 1.0s
  Attempt 3: OK
```

**`analyze`** runs many random requests and summarises them.

```console
$ retry-sim analyze --max-retries 3 --backoff-factor 0.5 --failure-rate 0.3
Policy: max_retries=3, backoff_factor=0.5, backoff_max=120.0
Simulated 1000 requests (failure_rate=30%)
  Success rate:    99.4%
  Avg attempts:    1.4
  Avg wait:        0.12s
  Median wait:     0.00s
  95th pct wait:   1.00s
  Max wait:        3.00s
  All-fail total:  3.00s
```

Add `--json` to either one to check a policy from a script.

<details>
<summary>All options</summary>

| Option | Command | Default | Meaning |
|---|---|---|---|
| `--max-retries` | both | `3` | Retries after the first attempt |
| `--backoff-factor` | both | `0.5` | Base of the exponential delay, in seconds |
| `--backoff-max` | both | `120` | Cap on a single delay, in seconds |
| `--failure-rate` | both | `0.5` | Chance that any attempt fails, 0 to 1 |
| `--seed` | both | random for `simulate`, `42` for `analyze` | Makes a run repeatable |
| `--failures` | `simulate` | none | Explicit pattern such as `1,1,0`; replaces `--failure-rate` |
| `--samples` | `analyze` | `1000` | Number of simulated requests |
| `--json` | both | off | Machine-readable output |

Negative or non-finite numbers, a failure rate outside 0 to 1, a malformed `--failures` pattern and `--samples` below 1 are usage errors with exit code 2.

</details>

## Python API

```python
from retry_sim import RetryPolicy, analyze_policy, simulate_retries

policy = RetryPolicy(max_retries=3, backoff_factor=0.5)

result = simulate_retries(policy, failure_sequence=[True, True, False])
print(result.summary())  # SUCCESS — 3 attempt(s), 2 retr(y/ies), 1.0s total backoff

stats = analyze_policy(policy, failure_rate=0.3, samples=1000)
assert stats["p95_wait_seconds"] <= 2.0  # a latency budget you can keep in a test
```

`stats["worst_case_wait"]` is the total backoff if every attempt fails (`total_backoff_if_all_fail` is an alias). `simulate_retries` also takes `max_simulation_steps` to bound a very large policy.

## How the delay is calculated

| Before retry | 1 | 2 | 3 | 4 | n |
|---|---|---|---|---|---|
| Delay | 0 | `factor * 2` | `factor * 4` | `factor * 8` | `min(backoff_max, factor * 2^(n-1))` |

- **The first retry is immediate.** That is what `urllib3` does, and a simulator that smoothed it over would give wrong totals.
- **Checked against the real thing.** `urllib3` is a development dependency, and a test compares this schedule with `Retry.get_backoff_time()`. The package itself has no runtime dependencies.
- **Repeatable by default.** `analyze` seeds each simulated request, so two policies are compared on the same luck and a CI check does not flake.
- **The theoretical worst case is reported separately.** With a low failure rate, 1000 samples may never hit it. "Max wait" is what the sample saw; "All-fail total" is the true bound.

## Limitations

- Waits are backoff only. Time spent in the request itself, including timeouts, is not added.
- Each attempt fails independently at a fixed rate. Real outages come in bursts; use `--failures` for those.
- Jitter and the `Retry-After` header are not modelled.

## Development

```bash
pip install -e ".[dev]"
pytest -q
ruff check . && ruff format --check . && mypy src/retry_sim
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [changelog](CHANGELOG.md).

## License

[MIT](LICENSE)
