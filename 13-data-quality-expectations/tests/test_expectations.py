import pandas as pd
import pytest

from dqx import not_null, unique, in_set, in_range, matches_regex, valid_date, Expectation


def df(**cols):
    return pd.DataFrame(cols)


def test_not_null_catches_none_and_blank():
    r = not_null("a").run(df(a=["x", None, "  "]))
    assert r.failed == 2 and not r.passed


def test_unique_flags_all_duplicates_and_ignores_nulls():
    r = unique("a").run(df(a=["1", "1", None, None, "2"]))
    assert r.failed == 2


def test_in_set_ignores_nulls():
    r = in_set("a", {"x"}).run(df(a=["x", "y", None]))
    assert r.failed == 1


def test_in_range_bounds_and_non_numeric():
    r = in_range("a", 0, 10).run(df(a=["5", "-1", "11", "abc", None]))
    assert r.failed == 3


def test_regex_full_match():
    r = matches_regex("a", r"\d{3}").run(df(a=["123", "1234", "ab"]))
    assert r.failed == 2


def test_valid_date_rejects_impossible_dates():
    r = valid_date("a").run(df(a=["2024-01-31", "2024-02-30", "garbage"]))
    assert r.failed == 2


def test_mostly_tolerates_small_failure_share():
    d = df(a=["x"] * 19 + [None])
    assert not_null("a", mostly=0.9).run(d).passed
    assert not not_null("a", mostly=0.99).run(d).passed


def test_missing_column_fails_all_rows():
    r = not_null("nope").run(df(a=[1, 2]))
    assert r.failed == 2


def test_invalid_severity_and_mostly():
    with pytest.raises(ValueError):
        Expectation("x", "a", lambda d: d["a"].isna(), severity="fatal")
    with pytest.raises(ValueError):
        Expectation("x", "a", lambda d: d["a"].isna(), mostly=2)


def test_failure_rate_and_sample():
    r = not_null("a").run(df(a=[None, "x", None, "y"]))
    assert r.failure_rate == 0.5 and r.sample_index == [0, 2]
