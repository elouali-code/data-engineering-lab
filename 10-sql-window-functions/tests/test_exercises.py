"""Each SQL exercise is checked against an independent pure-Python oracle."""
import csv
from collections import defaultdict
from datetime import date, timedelta

import pytest

from windowlab.db import DEFAULT_CSV, connect, exercises, run


@pytest.fixture(scope="module")
def con():
    return connect()


@pytest.fixture(scope="module")
def orders():
    with open(DEFAULT_CSV, newline="") as f:
        return [dict(r, order_id=int(r["order_id"]), amount=float(r["amount"])) for r in csv.DictReader(f)]


def test_all_exercises_run_and_return_rows(con):
    names = exercises()
    assert len(names) == 7
    for n in names:
        assert run(con, n), n


def test_running_total(con, orders):
    by_cust = defaultdict(list)
    for o in sorted(orders, key=lambda o: (o["customer_id"], o["order_date"], o["order_id"])):
        by_cust[o["customer_id"]].append(o)
    expected = {}
    for rows in by_cust.values():
        total = 0.0
        for o in rows:
            total += o["amount"]
            expected[o["order_id"]] = round(total, 2)
    got = {r["order_id"]: r["running_total"] for r in run(con, "01_running_total")}
    assert got == pytest.approx(expected)


def test_last_running_total_equals_customer_sum(con, orders):
    last = {}
    for r in run(con, "01_running_total"):
        last[r["customer_id"]] = r["running_total"]
    sums = defaultdict(float)
    for o in orders:
        sums[o["customer_id"]] += o["amount"]
    assert last == pytest.approx(sums, abs=0.011)


def test_rank_within_region(con, orders):
    totals = defaultdict(float)
    region_of = {}
    for o in orders:
        totals[o["customer_id"]] += o["amount"]
        region_of[o["customer_id"]] = o["region"]
    rows = run(con, "02_rank_customers_in_region")
    for region in {r["region"] for r in rows}:
        got = [r["customer_id"] for r in rows if r["region"] == region]
        exp = sorted((c for c in totals if region_of[c] == region), key=lambda c: -totals[c])
        assert got == exp
        assert [r["row_num"] for r in rows if r["region"] == region] == list(range(1, len(exp) + 1))


def test_monthly_growth(con, orders):
    monthly = defaultdict(float)
    for o in orders:
        monthly[o["order_date"][:7]] += o["amount"]
    months = sorted(monthly)
    rows = run(con, "03_monthly_growth")
    assert [r["month"] for r in rows] == months
    assert rows[0]["mom_pct"] is None and rows[0]["prev_revenue"] is None
    for prev, cur, r in zip(months, months[1:], rows[1:]):
        assert r["mom_pct"] == pytest.approx(100 * (monthly[cur] - monthly[prev]) / monthly[prev], abs=0.011)


def test_moving_average_has_warmup_frames(con, orders):
    rows = run(con, "04_moving_average")
    assert [r["window_size"] for r in rows][:3] == [1, 2, 3]
    monthly = defaultdict(float)
    for o in orders:
        monthly[o["order_date"][:7]] += o["amount"]
    vals = [monthly[m] for m in sorted(monthly)]
    for i, r in enumerate(rows):
        w = vals[max(0, i - 2): i + 1]
        assert r["ma3"] == pytest.approx(sum(w) / len(w), abs=0.011)


def test_streaks(con, orders):
    days = defaultdict(set)
    for o in orders:
        days[o["customer_id"]].add(date.fromisoformat(o["order_date"]))
    expected = set()
    for c, ds in days.items():
        ds = sorted(ds)
        start = prev = ds[0]
        for d in ds[1:] + [None]:
            if d is not None and d - prev == timedelta(days=1):
                prev = d
                continue
            n = (prev - start).days + 1
            if n >= 2:
                expected.add((c, start.isoformat(), prev.isoformat(), n))
            if d is not None:
                start = prev = d
    got = {(r["customer_id"], r["streak_start"], r["streak_end"], r["days"]) for r in run(con, "05_order_streaks")}
    assert got == expected and expected


def test_segments(con, orders):
    rows = run(con, "06_customer_segments")
    assert sum(r["pct_of_total"] for r in rows) == pytest.approx(100, abs=0.2)
    assert rows[-1]["cum_pct"] == pytest.approx(100, abs=0.01)
    quartiles = [r["quartile"] for r in rows]
    assert quartiles == sorted(quartiles) and set(quartiles) == {1, 2, 3, 4}
    assert [r["total"] for r in rows] == sorted((r["total"] for r in rows), reverse=True)


def test_latest_order_one_row_per_customer(con, orders):
    latest = {}
    for o in sorted(orders, key=lambda o: (o["order_date"], o["order_id"])):
        latest[o["customer_id"]] = o["order_id"]
    got = {r["customer_id"]: r["order_id"] for r in run(con, "07_latest_order")}
    assert got == latest


def test_generator_is_deterministic():
    from windowlab.generate import generate
    assert generate() == generate()
