import pytest

from slo.exposition import ParseError, parse, render
from slo.models import Scrape, SeriesKey
from slo.tsdb import TSDB


def test_render_parse_roundtrip():
    samples = {
        SeriesKey.of("http_requests_total", code="200"): 10,
        SeriesKey.of("http_requests_total", code="500"): 2.5,
        SeriesKey.of("up"): 1,
    }
    assert parse(render(samples)) == samples


def test_parse_skips_comments_and_rejects_garbage():
    assert parse("# HELP x\n\nfoo 3\n") == {SeriesKey.of("foo"): 3.0}
    with pytest.raises(ParseError):
        parse("not a metric line")
    with pytest.raises(ParseError):
        parse("foo abc")


def _db(values, name="c"):
    db = TSDB()
    for i, v in enumerate(values, 1):
        db.ingest(Scrape(i * 60, {SeriesKey.of(name): v}))
    return db


def test_increase_simple():
    db = _db([10, 20, 35, 50])
    k = SeriesKey.of("c")
    assert db.increase(k, 0, 240) == 50          # new series counts from 0
    assert db.increase(k, 60, 240) == 40         # baseline = sample at t=60
    assert db.increase(k, 120, 180) == 15


def test_increase_handles_counter_reset():
    db = _db([10, 20, 5, 15])                    # restart between 2nd and 3rd scrape
    k = SeriesKey.of("c")
    # 10 + 10 + 5 (post-reset value counts fully) + 10
    assert db.increase(k, 0, 240) == 35
    assert db.increase(k, 120, 240) == 15        # 5 + 10


def test_out_of_order_ingest_rejected():
    db = _db([1, 2])
    with pytest.raises(ValueError):
        db.ingest(Scrape(60, {SeriesKey.of("c"): 3}))


def test_series_label_matching():
    db = TSDB()
    db.ingest(Scrape(60, {SeriesKey.of("r", code="200"): 1, SeriesKey.of("r", code="500"): 1}))
    assert len(db.series("r")) == 2
    assert db.series("r", code="500") == [SeriesKey.of("r", code="500")]
