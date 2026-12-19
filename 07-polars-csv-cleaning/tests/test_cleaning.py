from datetime import date

import polars as pl
import pytest

from csvclean import clean, load_raw
from csvclean.cleaning import (deduplicate, parse_dates, parse_numbers,
                               standardize_fields, strip_and_normalize_text)

RAW = "data/customers_raw.csv"


@pytest.fixture(scope="module")
def result():
    return clean(load_raw(RAW))


def df(**cols):
    return pl.DataFrame(cols)


def test_strip_collapses_whitespace_and_nulls_empty():
    out = strip_and_normalize_text(df(a=["  x   y ", "", "z"]))
    assert out["a"].to_list() == ["x y", None, "z"]


def test_standardize_fields():
    out = standardize_fields(df(full_name=["alice MARTIN"], email=["A@B.COM"],
                                country=["france"]))
    assert out.row(0) == ("Alice Martin", "a@b.com", "FR")


def test_parse_dates_multiple_formats():
    out = parse_dates(df(signup_date=["2023-01-15", "15/02/2023", "2023/06/11", "2023-13-45"]))
    assert out["signup_date"].to_list() == [date(2023, 1, 15), date(2023, 2, 15),
                                            date(2023, 6, 11), None]


def test_parse_numbers_european_format():
    out = parse_numbers(df(monthly_spend=["1 050,00", "89.9", None], age=["3", "x", None]))
    assert out["monthly_spend"].to_list() == [1050.0, 89.9, None]
    assert out["age"].to_list() == [3, None, None]


def test_deduplicate_keeps_first():
    out = deduplicate(df(customer_id=["1", "1", "2"], v=[1, 2, 3]))
    assert out["v"].to_list() == [1, 3]


def test_end_to_end_counts(result):
    good, rejects = result
    assert good.height == 5
    assert rejects.height == 3
    assert good.height + rejects.height == 8  # 9 raw rows - 1 duplicate


def test_reject_reasons(result):
    _, rejects = result
    reasons = dict(rejects.select("customer_id", "reject_reason").iter_rows())
    assert reasons == {"4": "invalid_email", "5": "invalid_date", "8": "missing_name"}


def test_clean_output_invariants(result):
    good, _ = result
    assert good["customer_id"].is_unique().all()
    assert good["email"].str.contains("@").all()
    assert good.null_count().row(0) == (0,) * good.width
    assert set(good["country"]) <= {"FR", "ES", "IT", "DE", "PT"}


def test_imputation_uses_median(result):
    good, _ = result
    row = good.filter(pl.col("customer_id") == "3").row(0, named=True)
    assert row["age"] == 36  # median of 34, 29, 52, 38 -> 36
