import math

import pytest

from slo.burn import (budget_consumed_fraction, budget_remaining, burn_rate,
                      time_to_exhaustion)
from slo.models import DAY, HOUR, SLO, Scrape, SeriesKey
from slo.sli import availability, latency
from slo.tsdb import TSDB


def make_db(per_min_total=1000, per_min_err=1, minutes=600):
    db = TSDB()
    ok = err = 0
    for i in range(1, minutes + 1):
        ok += per_min_total - per_min_err
        err += per_min_err
        db.ingest(Scrape(i * 60, {
            SeriesKey.of("http_requests_total", code="200"): ok,
            SeriesKey.of("http_requests_total", code="500"): err,
        }))
    return db


def test_slo_validation():
    with pytest.raises(ValueError):
        SLO("x", 1.0)
    assert math.isclose(SLO("x", 0.999).error_budget, 0.001)


def test_availability_ratio():
    r = availability(make_db(), 0, 3600)
    assert r.total == 60_000 and r.bad == 60
    assert math.isclose(r.error_ratio, 0.001)


def test_burn_rate_one_means_exactly_on_budget():
    slo = SLO("a", 0.999, period=DAY)
    # error ratio 0.1% == budget -> burn rate 1
    assert math.isclose(burn_rate(make_db(), slo, HOUR, now=36000), 1.0)


def test_burn_rate_scales_with_errors():
    slo = SLO("a", 0.999, period=DAY)
    assert math.isclose(burn_rate(make_db(per_min_err=10), slo, HOUR, 36000), 10.0)


def test_no_traffic_is_not_an_outage():
    slo = SLO("a", 0.999)
    assert burn_rate(TSDB(), slo, HOUR, 3600) == 0.0


def test_budget_remaining():
    slo = SLO("a", 0.999, period=10 * HOUR)
    assert math.isclose(budget_remaining(make_db(per_min_err=1), slo, 36000), 0.0, abs_tol=1e-9)
    assert budget_remaining(make_db(per_min_err=0), slo, 36000) == 1.0
    assert budget_remaining(make_db(per_min_err=2), slo, 36000) < 0


def test_sre_workbook_numbers():
    # 14.4x for 1h burns 2% of a 30-day budget; 6x for 6h burns 5%; 1x for 3d burns 10%.
    p = 30 * DAY
    assert math.isclose(budget_consumed_fraction(14.4, HOUR, p), 0.02)
    assert math.isclose(budget_consumed_fraction(6, 6 * HOUR, p), 0.05)
    assert math.isclose(budget_consumed_fraction(1, 3 * DAY, p), 0.10)
    assert time_to_exhaustion(1, p) == p
    assert time_to_exhaustion(0, p) == math.inf


def test_latency_sli_uses_cumulative_bucket():
    db = TSDB()
    db.ingest(Scrape(60, {
        SeriesKey.of("http_request_duration_seconds_count"): 100,
        SeriesKey.of("http_request_duration_seconds_bucket", le="0.3"): 90,
    }))
    r = latency(db, 0, 60, 0.3)
    assert (r.good, r.total, r.bad) == (90, 100, 10)
