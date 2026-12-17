from streamwin.engine import LATE_UPDATE, ON_TIME, WindowEngine
from streamwin.events import Event
from streamwin.windows import Session, Sliding, Tumbling


def ev(ts, v=1.0, key="k", p=0):
    return Event(key, ts, v, p)


def test_window_fires_only_when_watermark_passes_end():
    e = WindowEngine(Tumbling(10), out_of_orderness=2)
    e.process(ev(1))
    e.process(ev(11))  # wm = 9 -> window [0,10) not yet closed
    assert e.results == []
    e.process(ev(12.5))  # wm = 10.5 -> fires
    assert [(r.start, r.pane, r.stats["count"]) for r in e.results] == [(0, ON_TIME, 1)]


def test_out_of_order_within_bound_is_included():
    e = WindowEngine(Tumbling(10), out_of_orderness=5)
    for ts in (1, 12, 8, 9):  # 8 and 9 arrive after 12 but wm = 7 -> still open
        e.process(ev(ts))
    e.finish()
    first = [r for r in e.results if r.start == 0][0]
    assert first.stats["count"] == 3


def test_late_event_dropped_to_side_output_without_lateness():
    e = WindowEngine(Tumbling(10), out_of_orderness=0, allowed_lateness=0)
    e.process(ev(1))
    e.process(ev(25))  # wm = 25 -> [0,10) fired and purged
    e.process(ev(3))
    assert len(e.late_dropped) == 1 and e.late_dropped[0].ts == 3
    e.finish()
    assert [r for r in e.results if r.start == 0][0].stats["count"] == 1


def test_allowed_lateness_emits_refined_result():
    e = WindowEngine(Tumbling(10), out_of_orderness=0, allowed_lateness=30)
    e.process(ev(1, 10))
    e.process(ev(15))  # fires [0,10)
    e.process(ev(3, 5))  # late but within lateness
    panes = [(r.pane, r.stats["count"], r.stats["sum"]) for r in e.results if r.start == 0]
    assert panes == [(ON_TIME, 1, 10), (LATE_UPDATE, 2, 15)]
    assert e.late_dropped == []


def test_state_purged_after_allowed_lateness():
    e = WindowEngine(Tumbling(10), out_of_orderness=0, allowed_lateness=5)
    e.process(ev(1))
    e.process(ev(40))  # wm=40 >= 10+5 -> purged
    e.process(ev(2))
    assert len(e.late_dropped) == 1
    assert all(k[1][0] != 0 for k in e._state)


def test_keys_are_independent():
    e = WindowEngine(Tumbling(10))
    e.run([ev(1, key="a"), ev(2, key="b"), ev(3, key="a")])
    counts = {r.key: r.stats["count"] for r in e.results}
    assert counts == {"a": 2, "b": 1}


def test_sliding_event_counted_in_each_window():
    e = WindowEngine(Sliding(20, 10))
    e.run([ev(15)])
    assert sorted((r.start, r.end) for r in e.results) == [(0, 20), (10, 30)]


def test_multi_partition_watermark_waits_for_slowest():
    e = WindowEngine(Tumbling(10), out_of_orderness=0)
    e.process(ev(5, p=0))
    e.process(ev(50, p=0))  # partition 1 never seen -> wm = 50
    e.process(ev(2, p=1))  # partition 1 appears with old data: wm drops to 2 but never regresses
    assert e.current_watermark() == 50


def test_session_merge_on_bridging_late_event():
    e = WindowEngine(Session(5), out_of_orderness=0, allowed_lateness=100)
    e.process(ev(0))
    e.process(ev(9))  # gap 9 >= 5 -> separate sessions; first fires at wm=9
    e.process(ev(30))  # wm=30 -> second fires too
    on_time = [(r.start, r.end) for r in e.results if r.pane == ON_TIME]
    assert on_time == [(0, 5), (9, 14)]
    e.process(ev(4.5))  # bridges? [4.5,9.5) overlaps both -> merged into one
    upd = [r for r in e.results if r.pane == LATE_UPDATE][-1]
    assert (upd.start, upd.end, upd.stats["count"]) == (0, 14, 3)


def test_rejects_negative_lateness():
    import pytest

    with pytest.raises(ValueError):
        WindowEngine(Tumbling(10), allowed_lateness=-1)
