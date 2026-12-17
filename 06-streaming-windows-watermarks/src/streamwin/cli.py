"""Run the same stream through several configurations and compare accuracy."""
from __future__ import annotations

import argparse

from .engine import LATE_UPDATE, WindowEngine
from .events import generate_events
from .oracle import batch_truth, compare
from .windows import Session, Sliding, Tumbling


def run_config(events, name, assigner, bound, lateness):
    eng = WindowEngine(assigner, out_of_orderness=bound, allowed_lateness=lateness)
    results = eng.run(events)
    stats = compare(results, batch_truth(events, assigner))
    updates = sum(1 for r in results if r.pane == LATE_UPDATE)
    return (
        f"{name:<26} bound={bound:<5} lateness={lateness:<5} panes={len(results):<5} "
        f"late_updates={updates:<4} dropped={len(eng.late_dropped):<4} exact={stats['exact_ratio']:.1%}"
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--events", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args(argv)
    events = generate_events(n=args.events, seed=args.seed)
    print(f"{len(events)} events, arrival order (out of order by event time)\n")
    for assigner, name in [(Tumbling(10), "tumbling(10s)"), (Sliding(30, 10), "sliding(30s,10s)"), (Session(8), "session(gap=8s)")]:
        for bound, lateness in [(0, 0), (5, 0), (5, 120)]:
            print(run_config(events, name, assigner, bound, lateness))
        print()


if __name__ == "__main__":
    main()
