"""Cleaning steps. Each step is a pure function DataFrame -> DataFrame,
so it can be tested alone and chained with ``DataFrame.pipe``."""
from __future__ import annotations

import polars as pl

COUNTRY_MAP = {
    "FR": "FR", "FRANCE": "FR",
    "ES": "ES", "SPAIN": "ES",
    "IT": "IT", "ITALY": "IT",
    "DE": "DE", "GERMANY": "DE",
    "PT": "PT", "PORTUGAL": "PT",
}
EMAIL_RE = r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$"
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"]


def load_raw(path: str) -> pl.DataFrame:
    """Read everything as text: type inference on dirty data hides problems."""
    return pl.read_csv(path, infer_schema=False)


def strip_and_normalize_text(df: pl.DataFrame) -> pl.DataFrame:
    """Trim, collapse inner whitespace, turn empty strings into nulls."""
    cols = [c for c, t in df.schema.items() if t == pl.String]
    return df.with_columns(
        pl.col(c).str.strip_chars().str.replace_all(r"\s+", " ")
        .replace("", None).alias(c)
        for c in cols
    )


def standardize_fields(df: pl.DataFrame) -> pl.DataFrame:
    return df.with_columns(
        pl.col("full_name").str.to_titlecase(),
        pl.col("email").str.to_lowercase(),
        pl.col("country").str.to_uppercase().replace_strict(COUNTRY_MAP, default=None),
    )


def parse_dates(df: pl.DataFrame) -> pl.DataFrame:
    """Try several formats in turn; the first one that parses wins."""
    parsed = pl.coalesce(
        pl.col("signup_date").str.to_date(fmt, strict=False) for fmt in DATE_FORMATS
    )
    return df.with_columns(parsed.alias("signup_date"))


def parse_numbers(df: pl.DataFrame) -> pl.DataFrame:
    """Handle European formats such as '1 050,00' -> 1050.0."""
    spend = (
        pl.col("monthly_spend").str.replace_all(" ", "").str.replace(",", ".")
        .cast(pl.Float64, strict=False)
    )
    return df.with_columns(spend.alias("monthly_spend"),
                           pl.col("age").cast(pl.Int64, strict=False))


def deduplicate(df: pl.DataFrame) -> pl.DataFrame:
    return df.unique(subset="customer_id", keep="first", maintain_order=True)


def add_reject_reason(df: pl.DataFrame) -> pl.DataFrame:
    """Label each row with the first failing rule (null = valid)."""
    reason = (
        pl.when(pl.col("full_name").is_null()).then(pl.lit("missing_name"))
        .when(~pl.col("email").str.contains(EMAIL_RE)).then(pl.lit("invalid_email"))
        .when(pl.col("signup_date").is_null()).then(pl.lit("invalid_date"))
        .when(pl.col("country").is_null()).then(pl.lit("unknown_country"))
        .when(pl.col("age").is_not_null() & ~pl.col("age").is_between(16, 110))
        .then(pl.lit("age_out_of_range"))
        .otherwise(None)
    )
    return df.with_columns(reason.alias("reject_reason"))


def impute(df: pl.DataFrame) -> pl.DataFrame:
    """Fill missing numeric values with the median of valid rows."""
    return df.with_columns(
        pl.col("age").fill_null(pl.col("age").median()),
        pl.col("monthly_spend").fill_null(pl.col("monthly_spend").median()),
    )


def clean(raw: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Return (clean, rejects). Rejects keep the reason for auditing."""
    staged = (
        raw.pipe(strip_and_normalize_text)
        .pipe(standardize_fields)
        .pipe(parse_dates)
        .pipe(parse_numbers)
        .pipe(deduplicate)
        .pipe(add_reject_reason)
    )
    rejects = staged.filter(pl.col("reject_reason").is_not_null())
    good = staged.filter(pl.col("reject_reason").is_null()).drop("reject_reason")
    return impute(good), rejects
