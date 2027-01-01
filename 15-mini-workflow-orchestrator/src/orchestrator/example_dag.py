"""Example pipeline: a daily sales ETL built from deterministic fake data."""
from __future__ import annotations

import os
import random

from .dag import DAG, Context, SkipTask


def build_dag() -> DAG:
    dag = DAG("daily_sales", depends_on_past=False)

    @dag.task(retries=2, retry_delay=0.05)
    def extract_orders(ctx: Context):
        rng = random.Random(ctx.logical_date.toordinal())
        return [{"order": i, "amount": round(rng.uniform(5, 200), 2)}
                for i in range(rng.randint(8, 15))]

    @dag.task(retries=3, retry_delay=0.05)
    def extract_fx(ctx: Context):
        # Flaky API: on even days the first two attempts time out.
        if ctx.logical_date.day % 2 == 0 and ctx.attempt < 3:
            raise TimeoutError("fx service timeout")
        return 1.0 + (ctx.logical_date.day % 5) / 100

    @dag.task(deps=["extract_orders"])
    def validate(ctx: Context):
        if not ctx.pull("extract_orders"):
            raise ValueError("no orders extracted")
        return len(ctx.pull("extract_orders"))

    @dag.task(deps=["validate", "extract_orders", "extract_fx"])
    def transform(ctx: Context):
        if os.environ.get("ORCH_POISON_DATE") == ctx.logical_date.isoformat():
            raise RuntimeError("poison date: simulated transform bug")
        fx = ctx.pull("extract_fx")
        return round(sum(o["amount"] for o in ctx.pull("extract_orders")) * fx, 2)

    @dag.task(deps=["transform"])
    def load(ctx: Context):
        return {"table": "sales_daily", "revenue": ctx.pull("transform")}

    @dag.task(deps=["load"])
    def weekend_report(ctx: Context):
        if ctx.logical_date.weekday() < 5:
            raise SkipTask()  # only produced on weekends
        return "weekend digest sent"

    @dag.task(deps=["transform", "load"], trigger_rule="one_failed")
    def alert_on_failure(ctx: Context):
        return "alert sent"

    @dag.task(deps=["load", "alert_on_failure"], trigger_rule="all_done")
    def cleanup(ctx: Context):
        return "temp files removed"

    return dag
