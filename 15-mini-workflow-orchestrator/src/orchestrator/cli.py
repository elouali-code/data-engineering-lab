"""Command line: graph / run / backfill / status for the example DAG."""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .example_dag import build_dag
from .runner import run_dag_run
from .scheduler import Schedule, backfill
from .state import SUCCESS, StateStore


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="orchestrator")
    p.add_argument("--db", default=":memory:", help="SQLite state file (default: in-memory)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("graph", help="print the DAG")
    r = sub.add_parser("run", help="run (or resume) one logical date")
    r.add_argument("--date", required=True, type=date.fromisoformat)
    b = sub.add_parser("backfill", help="run every missing date in a range")
    b.add_argument("--start", required=True, type=date.fromisoformat)
    b.add_argument("--end", required=True, type=date.fromisoformat)
    sub.add_parser("status", help="show stored runs")
    args = p.parse_args(argv)

    dag = build_dag()
    if args.cmd == "graph":
        print(dag.render())
        return 0
    store = StateStore(args.db)
    if args.cmd == "run":
        report = run_dag_run(dag, args.date, store)
        print(report.summary())
        return 0 if report.state == SUCCESS else 1
    if args.cmd == "backfill":
        result = backfill(dag, Schedule(args.start), store, args.start, args.end,
                          on_run=lambda rep: print(rep.summary()))
        for d, outcome in result.outcomes:
            print(f"{d}  {outcome}")
        return 1 if result.count("ran_failed") or result.count("blocked") else 0
    for d, state in store.runs(dag.name):
        print(f"{d}  {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
