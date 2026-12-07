# retry-sim

Simulate HTTP retry/backoff policies — see exactly how they behave under failure before you ship them.

Tuning retry policies is guesswork: How long will clients wait during an outage? How many requests hit a struggling server? Is `backoff_factor=0.5` enough? `retry-sim` answers these with exact numbers.

## What it does

- **`simulate`** — runs one simulated request sequence and shows each attempt, backoff, and outcome
- **`analyze`** — runs 1000+ simulations and reports success rate, average/p50/p95 wait times, and worst-case total backoff

Median and 95th-percentile waits are linearly interpolated between sorted sample values.

Compatible with `requests`/`urllib3` retry semantics (`max_retries`, `backoff_factor`,
`backoff_max`, exponential backoff):

like urllib3, nothing is slept before the first retry, then the delay is

`backoff_factor * 2`, `* 4`, `* 8`, … for each further retry. Delays are capped at
`backoff_max` (120 seconds by default), matching urllib3's default.

Simulations cover the complete retry policy. If you need a bound on a very large
policy, pass `max_simulation_steps` to `simulate_retries`.

## Install

`retry-sim` is not published on PyPI yet, so `pip install retry-sim` will not work.
Install it from the repository instead:

```bash
pip install "retry-sim @ git+https://github.com/Thush099/retry-sim.git"
```

Or work from a clone (this is also the development setup):

```bash
git clone https://github.com/Thush099/retry-sim.git
cd retry-sim
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

Invalid arguments (negative `--max-retries`, negative or non-finite
`--backoff-factor` or `--backoff-max`, `--failure-rate` outside 0–1, malformed
`--failures`, `--samples` below 1) are rejected with a usage error and exit code 2
instead of crashing.

### Simulate an outage where every attempt fails

```bash
retry-sim simulate --max-retries 3 --backoff-factor 0.5 --failures 1,1,1,1,1
```

```
GAVE UP — 4 attempt(s), 3 retr(y/ies), 3.0s total backoff
  Attempt 1: FAILED → retry in 0.0s
  Attempt 2: FAILED → retry in 1.0s
  Attempt 3: FAILED → retry in 2.0s
  Attempt 4: FAILED → giving up
```

### Simulate an explicit failure pattern

```bash
retry-sim simulate --failures 1,1,0 --backoff-factor 0.5
```

```
SUCCESS — 3 attempt(s), 2 retr(y/ies), 1.0s total backoff
  Attempt 1: FAILED → retry in 0.0s
  Attempt 2: FAILED → retry in 1.0s
  Attempt 3: OK
```

### Analyze a policy across 1000 simulated requests

```bash
retry-sim analyze --max-retries 3 --backoff-factor 0.5 --failure-rate 0.3
```

```
Policy: max_retries=3, backoff_factor=0.5
Simulated 1000 requests (failure_rate=30%)
  Success rate:    99.4%
  Avg attempts:    1.4
  Avg wait:        0.12s
  Median wait:     0.00s
  95th pct wait:   1.00s
  Max wait:        3.00s
  All-fail total:  3.00s
```

### JSON output for CI

```bash
retry-sim analyze --max-retries 5 --backoff-factor 2.0 --json
```

## Python API

```python
from retry_sim import RetryPolicy, simulate_retries, analyze_policy

policy = RetryPolicy(max_retries=3, backoff_factor=0.5)  # backoff_max defaults to 120s

# Single simulation
result = simulate_retries(policy, failure_sequence=[True, True, False])
print(result.summary())  # "SUCCESS — 3 attempt(s), 2 retr(y/ies), 1.0s total backoff"

# Statistical analysis
stats = analyze_policy(policy, failure_rate=0.3, samples=1000)
print(f"Success rate: {stats['success_rate']:.1%}")
print(f"P95 wait: {stats['p95_wait_seconds']:.1f}s")
```

`worst_case_wait` is the total backoff if every attempt fails;
`total_backoff_if_all_fail` is kept as an equivalent alias.

## Why this matters

- **Capacity planning** — know how many requests hit a struggling backend during an outage
- **SLA tuning** — set `max_retries`/`backoff_factor` so p95 latency stays within budget
- **Client UX** — understand worst-case wait before giving up
- **CI gates** — verify retry config changes don't worsen tail latency

## Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## License

MIT
