import pytest

from streamwin.cli import main
from streamwin.engine import WindowEngine
from streamwin.events import generate_events
from streamwin.oracle import batch_truth, compare
from streamwin.windows import Session, Sliding, Tumbling

ASSIGNERS = [Tumbling(10), Sliding(30, 10), Session(8)]


def test_generator_is_deterministic_and_out_of_order():
    a = generate_events(n=300, seed=1)
    assert a == generate_events(n=300, seed=1)
    ts = [e.ts for e in a]
    assert ts != sorted(ts)


@pytest.mark.parametrize("assigner", ASSIGNERS)
def test_huge_lateness_converges_to_batch_truth(assigner):
    events = generate_events(n=800, seed=3)
    eng = WindowEngine(assigner, out_of_orderness=5, allowed_lateness=10_000)
    stats = compare(eng.run(events), batch_truth(events, assigner))
    assert stats["exact_ratio"] == 1.0
    assert eng.late_dropped == []


@pytest.mark.parametrize("assigner", [Tumbling(10), Sliding(30, 10)])
def test_zero_lateness_loses_accuracy_and_reports_drops(assigner):
    events = generate_events(n=800, seed=3, late_fraction=0.1)
    eng = WindowEngine(assigner, out_of_orderness=0, allowed_lateness=0)
    stats = compare(eng.run(events), batch_truth(events, assigner))
    assert stats["exact_ratio"] < 1.0
    assert len(eng.late_dropped) > 0


def test_cli_runs(capsys):
    main(["--events", "300", "--seed", "1"])
    out = capsys.readouterr().out
    assert "tumbling(10s)" in out and "exact=" in out
