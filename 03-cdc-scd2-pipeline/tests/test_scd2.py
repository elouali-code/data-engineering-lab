from datetime import datetime

from cdc.asof import customer_as_of
from cdc.ingest import ingest_file
from cdc.quality import run_checks
from cdc.scd2 import rebuild_all, rebuild_keys
from cdc.store import OPEN_END
from conftest import ev


def load(con, make_file, events, name="a.jsonl"):
    r = ingest_file(con, make_file(name, events))
    rebuild_keys(con, r.affected_keys)


def hist(con, cid=1):
    return con.execute("""SELECT city, tier, is_deleted, valid_from, valid_to, is_current
                          FROM dim_customer WHERE customer_id=? ORDER BY valid_from""", [cid]).fetchall()


def test_insert_creates_open_row(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00")])
    (row,) = hist(con)
    assert row[5] and row[4] == datetime.fromisoformat(OPEN_END)


def test_update_closes_previous_version(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"),
                          ev(2, 1, "U", "2024-02-01T00:00:00", city="Lyon")])
    h = hist(con)
    assert [r[0] for r in h] == ["Paris", "Lyon"]
    assert h[0][4] == h[1][3] == datetime(2024, 2, 1)
    assert [r[5] for r in h] == [False, True]


def test_noop_update_creates_no_version(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"), ev(2, 1, "U", "2024-02-01T00:00:00")])
    assert len(hist(con)) == 1


def test_delete_is_soft_and_reinsert_reopens(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"), ev(2, 1, "D", "2024-02-01T00:00:00"),
                          ev(3, 1, "I", "2024-03-01T00:00:00", city="Nantes")])
    h = hist(con)
    assert [(r[0], r[2]) for r in h] == [("Paris", False), (None, True), ("Nantes", False)]


def test_late_event_is_inserted_in_the_middle(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"),
                          ev(2, 1, "U", "2024-03-01T00:00:00", city="Lyon")], "a.jsonl")
    # arrives later but happened in February
    load(con, make_file, [ev(3, 1, "U", "2024-02-01T00:00:00", city="Lille")], "b.jsonl")
    assert [r[0] for r in hist(con)] == ["Paris", "Lille", "Lyon"]
    assert all(r.passed for r in run_checks(con))


def test_same_timestamp_resolved_by_offset(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"),
                          ev(2, 1, "U", "2024-02-01T00:00:00", city="Lyon"),
                          ev(3, 1, "U", "2024-02-01T00:00:00", city="Lille")])
    assert hist(con)[-1][0] == "Lille"


def test_incremental_equals_full_rebuild(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"), ev(2, 2, "I", "2024-01-05T00:00:00")], "a.jsonl")
    load(con, make_file, [ev(3, 1, "U", "2024-01-20T00:00:00", tier="gold"),
                          ev(4, 2, "U", "2024-01-02T00:00:00", city="Lyon")], "b.jsonl")
    snap = lambda: con.execute("SELECT * FROM dim_customer ORDER BY customer_id, valid_from").fetchall()
    before = snap()
    rebuild_all(con)
    assert snap() == before


def test_untouched_keys_not_rewritten(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"), ev(2, 2, "I", "2024-01-01T00:00:00")], "a.jsonl")
    sk2 = con.execute("SELECT customer_sk FROM dim_customer WHERE customer_id=2").fetchone()
    assert rebuild_keys(con, [1]) == 1
    assert con.execute("SELECT customer_sk FROM dim_customer WHERE customer_id=2").fetchone() == sk2


def test_as_of_lookup(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"),
                          ev(2, 1, "U", "2024-02-01T00:00:00", city="Lyon")])
    assert customer_as_of(con, 1, datetime(2024, 1, 15))[2] is not None
    assert customer_as_of(con, 1, datetime(2024, 1, 15))[3] == "Paris"
    assert customer_as_of(con, 1, datetime(2024, 2, 1))[3] == "Lyon"   # half-open boundary
    assert customer_as_of(con, 1, datetime(2023, 12, 1)) is None


def test_quality_checks_detect_corruption(con, make_file):
    load(con, make_file, [ev(1, 1, "I", "2024-01-01T00:00:00"), ev(2, 1, "U", "2024-02-01T00:00:00", city="Lyon")])
    con.execute("UPDATE dim_customer SET is_current = TRUE")
    failed = {r.name for r in run_checks(con) if not r.passed}
    assert "exactly_one_current_per_key" in failed
    assert "current_rows_are_open_ended" in failed
