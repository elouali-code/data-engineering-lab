"""Command line entry point: ``python -m cdc.cli demo``."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from . import asof
from .generator import generate, generate_orders
from .pipeline import run_incremental
from .quality import run_checks
from .store import connect


def demo(workdir: Path) -> None:
    shutil.rmtree(workdir, ignore_errors=True)
    landing = workdir / "landing"
    landing.mkdir(parents=True)
    con = connect(str(workdir / "warehouse.duckdb"))
    files = generate(landing)
    # Simulate batches arriving over time by hiding files and releasing them one by one.
    staging = workdir / "arrived"
    staging.mkdir()
    for f in files:
        shutil.copy(f, staging / f.name)
        s = run_incremental(con, staging)
        print(f"[{f.name}] new_events={s.events_new} rejected={s.rejected} "
              f"keys_rebuilt={s.keys_rebuilt} versions={s.versions_written}")
    # Re-run with nothing new: must be a no-op.
    s = run_incremental(con, staging)
    print(f"[re-run] new_events={s.events_new} (idempotent)")

    print("\nQuality checks:")
    for r in run_checks(con):
        print(f"  {'PASS' if r.passed else 'FAIL'}  {r.name}")

    n_cur, n_all = con.execute(
        "SELECT count(*) FILTER (WHERE is_current), count(*) FROM dim_customer").fetchone()
    print(f"\ndim_customer: {n_all} versions, {n_cur} current")
    generate_orders(con)
    print("\nRevenue by tier at order time:")
    for tier, n, rev in asof.revenue_by_tier_at_order_time(con):
        print(f"  {tier:8s} orders={n:4d} revenue={rev}")
    print("\nHistory of customer 1:")
    for row in con.execute("""SELECT valid_from, valid_to, city, tier, is_deleted
                              FROM dim_customer WHERE customer_id = 1 ORDER BY valid_from""").fetchall():
        print("  ", row)


def main() -> None:
    p = argparse.ArgumentParser(prog="cdc")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--workdir", type=Path, default=Path("data/demo"))
    args = p.parse_args()
    if args.cmd == "demo":
        demo(args.workdir)


if __name__ == "__main__":
    main()
