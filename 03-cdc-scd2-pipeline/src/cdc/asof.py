"""Point-in-time ("as of") access to the SCD2 dimension."""
from __future__ import annotations

from datetime import datetime

import duckdb


def customer_as_of(con: duckdb.DuckDBPyConnection, customer_id: int, ts: datetime):
    """Return the version of a customer valid at ``ts`` (half-open interval)."""
    return con.execute(
        """SELECT customer_id, name, email, city, tier, is_deleted, valid_from, valid_to
           FROM dim_customer
           WHERE customer_id = ? AND valid_from <= ? AND ? < valid_to""",
        [customer_id, ts, ts],
    ).fetchone()


def revenue_by_tier_at_order_time(con: duckdb.DuckDBPyConnection):
    """Join each order to the dimension version valid when the order was placed.

    This is the whole point of SCD2: revenue is attributed to the tier the
    customer had *at the time*, not the tier they have today.
    """
    return con.execute(
        """SELECT coalesce(d.tier, 'unknown') AS tier,
                  count(*) AS orders, round(sum(f.amount), 2) AS revenue
           FROM fact_orders f
           LEFT JOIN dim_customer d
             ON d.customer_id = f.customer_id
            AND d.valid_from <= f.order_ts AND f.order_ts < d.valid_to
            AND NOT d.is_deleted
           GROUP BY 1 ORDER BY 1"""
    ).fetchall()
