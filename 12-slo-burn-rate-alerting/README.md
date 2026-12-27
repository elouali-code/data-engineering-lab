# 12 - SLO Burn-Rate Alerting

**Level: Advanced**

## Goal
Understand how modern observability teams alert on reliability: define an SLO, track the error budget, and page only when the budget is burning too fast, using **multi-window, multi-burn-rate** alerts (Google SRE Workbook, ch. 5). Everything is built from scratch in pure Python (no Prometheus needed) and the same policy is exported as real Prometheus alerting rules.

## Architecture

```
 simulator (scenarios, seeded RNG)
      |  scrape every 60 s  (Prometheus counters / histogram buckets)
      v
 exposition.py  <-- text format render/parse
      |
      v
 tsdb.py  (reset-corrected cumulative counters, O(log n) increase())
      |
      v
 sli.py  (availability, latency from cumulative buckets)
      |
      v
 burn.py (burn rate, budget remaining, time to exhaustion)
      |
      v
 alerting.py  (rules: long AND short window > threshold; replay -> alert timeline)
      |                         \
      v                          v
 cli.py (report)            promrules.py (PromQL YAML export)
```

## Tech stack
Python 3.10+, pytest. No external services, no API keys, no data files (traffic is generated deterministically).

## How to run
```bash
cd 12-slo-burn-rate-alerting
make install      # pip install pytest
make demo         # runs the outage, slow-burn and blip scenarios
make test         # 33 tests

PYTHONPATH=src python3 -m slo.cli --scenario restart
PYTHONPATH=src python3 -m slo.cli --scenario latency --latency 0.3 --target 0.99
PYTHONPATH=src python3 -m slo.cli --prom-rules
```

Example output (`outage`): fast-burn and medium-burn pages fire within minutes of the 50%-error outage, resolve after it ends, and a slow-burn ticket follows; the budget ends negative.

## How it works
- `models.py` - `SLO` (target, period, optional latency bound), `SeriesKey`, `Scrape`.
- `exposition.py` - renders and parses the Prometheus text format (labels, comments, errors).
- `tsdb.py` - stores counters. At ingest it keeps a **reset-corrected cumulative sum**, so `increase(start, end)` is a difference of two prefix values found with `bisect`. This is why replaying days of one-minute data is fast and why restarts do not distort rates.
- `simulator.py` - seeded traffic with error and slow-request rates as functions of time; scenarios: `outage`, `slow-burn`, `blip`, `restart`, `latency`.
- `sli.py` - availability = non-5xx / total; latency = `le=threshold` bucket / `_count`. No traffic gives error ratio 0 (no data is not an outage).
- `burn.py` - `burn = error_ratio / (1 - target)`; budget remaining; time to exhaustion.
- `alerting.py` - `Rule(long, short, threshold)` fires only if **both** windows exceed the threshold. `replay` steps through time and builds fired/resolved intervals; `detection_time` gives the analytical time-to-fire, which the tests check against the simulation.
- `promrules.py` - the same rules as PromQL `expr` with `and` over both windows.

Default rules (30-day budget share consumed): 14.4x over 1h/5m (2%, page), 6x over 6h/30m (5%, page), 1x over 3d/6h (10%, ticket).

## Key concepts to study
- SLI vs SLO vs SLA; error budget = 1 - target.
- Burn rate and why thresholds are expressed as budget share per window.
- Why single-threshold alerts are noisy or slow, and how the long window gives significance while the short window gives fast reset.
- Counter semantics: monotonic, resets on restart, `rate`/`increase` extrapolation.
- Histogram buckets are cumulative; a latency SLO must align with a bucket boundary.
- Page vs ticket severities and alert fatigue.

## Possible improvements
- Per-endpoint / per-tenant SLOs with label aggregation.
- Alert `for:` durations and notification de-duplication/grouping.
- Rolling-window SLOs vs calendar-window SLOs and budget policies (freeze deploys at 0%).
- Handle scrape gaps and staleness; add recording rules for speed.
- Run the generated rules against a real Prometheus with `promtool test rules`.

## Interview questions
1. **What is a burn rate?** The ratio of the observed error ratio to the allowed one (1 - SLO). 1 means the budget lasts exactly the SLO period; 14.4 over 1h burns 2% of a 30-day budget.
2. **Why use two windows in one alert?** The long window ensures the problem has consumed meaningful budget (precision); the short window ensures it is still happening, so the alert resets quickly after recovery (reset time).
3. **Why can a 2-minute spike with 20% errors not page you?** Over 1h it only reaches ~6.7x burn, below 14.4x, and costs about 0.3% of a 30-day budget: not worth waking someone.
4. **How do counter resets affect `increase`?** A drop in value means a restart; the post-reset value is counted as increase from zero. Ignoring that would give negative or undercounted rates.
5. **Why do latency SLOs use histogram buckets rather than averages?** Averages hide tail latency. The cumulative `le` bucket gives the exact share of requests under the bound, and it aggregates across instances, unlike precomputed quantiles.
