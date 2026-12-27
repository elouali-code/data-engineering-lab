import math

import pytest

from slo.alerting import DEFAULT_RULES, Rule, detection_time, evaluate, replay
from slo.models import DAY, HOUR, MINUTE, SLO
from slo.simulator import Scenario, run, scenarios

SLO_AVAIL = SLO("availability", 0.999, period=7 * DAY)
STEP = 5 * MINUTE


@pytest.fixture(scope="module")
def results():
    out = {}
    for name, sc in scenarios().items():
        db = run(sc)
        slo = SLO("latency", 0.99, period=7 * DAY, latency_threshold=0.3) if name == "latency" else SLO_AVAIL
        out[name] = replay(db, slo, DEFAULT_RULES, HOUR, sc.duration, STEP)
    return out


def names(alerts, severity=None):
    return {a.rule.name for a in alerts if severity in (None, a.rule.severity)}


def test_outage_pages_then_resolves(results):
    alerts = results["outage"]
    assert "fast-burn" in names(alerts, "page")
    fast = next(a for a in alerts if a.rule.name == "fast-burn")
    assert 4 * DAY < fast.fired_at <= 4 * DAY + 15 * MINUTE   # detected quickly
    assert fast.resolved_at is not None and fast.resolved_at <= 4 * DAY + 45 * MINUTE


def test_slow_burn_creates_ticket_but_never_pages(results):
    alerts = results["slow-burn"]
    assert names(alerts) == {"slow-burn"}
    assert names(alerts, "page") == set()


def test_short_blip_does_not_alert(results):
    # 5m window screams, but the 1h long window stays below 14.4x: no page.
    assert results["blip"] == []


def test_counter_resets_do_not_cause_alerts(results):
    assert results["restart"] == []


def test_latency_slo_alerts(results):
    assert "fast-burn" in names(results["latency"], "page")


def test_healthy_baseline_is_quiet():
    sc = Scenario("healthy", "nothing wrong", duration=2 * DAY)
    assert replay(run(sc), SLO_AVAIL, DEFAULT_RULES, HOUR, sc.duration, STEP) == []


def test_simulation_is_deterministic():
    sc = scenarios()["outage"]
    a = replay(run(sc), SLO_AVAIL, DEFAULT_RULES, HOUR, sc.duration, STEP)
    b = replay(run(sc), SLO_AVAIL, DEFAULT_RULES, HOUR, sc.duration, STEP)
    assert [(x.rule.name, x.fired_at, x.resolved_at) for x in a] == \
           [(x.rule.name, x.fired_at, x.resolved_at) for x in b]


def test_short_window_stops_alert_after_incident_ends():
    # Without the short window the alert would stay up ~1h after recovery.
    sc = scenarios()["outage"]
    db = run(sc)
    end_of_incident = 4 * DAY + 30 * MINUTE
    state = evaluate(db, SLO_AVAIL, DEFAULT_RULES, end_of_incident + 10 * MINUTE)
    firing, long_b, short_b = state["fast-burn"]
    assert long_b >= 14.4 and short_b < 14.4 and not firing


def test_detection_time_matches_simulation():
    rule = DEFAULT_RULES[0]
    expected = detection_time(rule, 0.50, SLO_AVAIL)
    assert math.isclose(expected, 14.4 * 0.001 * HOUR / 0.5)        # ~104 s
    sc = Scenario("total", "", duration=3 * HOUR,
                  error_rate=lambda t: 0.50 if t > HOUR else 0.0)
    alerts = replay(run(sc), SLO_AVAIL, (rule,), 30 * MINUTE, sc.duration, MINUTE)
    delay = alerts[0].fired_at - HOUR
    assert expected <= delay <= expected + 3 * MINUTE


def test_detection_time_infinite_below_threshold():
    assert detection_time(DEFAULT_RULES[0], 0.001, SLO_AVAIL) == math.inf


@pytest.mark.parametrize("kwargs", [
    dict(threshold=0), dict(short_window=2 * HOUR), dict(severity="sms")])
def test_rule_validation(kwargs):
    base = dict(name="r", severity="page", long_window=HOUR, short_window=5 * MINUTE, threshold=2)
    with pytest.raises(ValueError):
        Rule(**{**base, **kwargs})
