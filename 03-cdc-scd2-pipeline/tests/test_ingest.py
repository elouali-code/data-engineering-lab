from cdc.ingest import ingest_directory, ingest_file
from conftest import ev


def test_ingest_is_idempotent_by_file(con, make_file):
    p = make_file("a.jsonl", [ev(1, 1, "I", "2024-01-01T00:00:00")])
    assert ingest_file(con, p).events_new == 1
    assert ingest_file(con, p).events_new == 0
    assert con.execute("SELECT count(*) FROM raw_events").fetchone()[0] == 1


def test_duplicate_events_across_files_dropped(con, make_file, tmp_path):
    e = ev(1, 1, "I", "2024-01-01T00:00:00")
    make_file("a.jsonl", [e])
    make_file("b.jsonl", [e, ev(2, 1, "U", "2024-01-02T00:00:00", city="Lyon")])
    r = ingest_directory(con, tmp_path)
    assert r.events_read == 3 and r.events_new == 2


def test_duplicates_inside_one_file(con, make_file):
    e = ev(1, 1, "I", "2024-01-01T00:00:00")
    assert ingest_file(con, make_file("a.jsonl", [e, e])).events_new == 1


def test_malformed_lines_go_to_dead_letter(con, make_file):
    p = make_file("a.jsonl", [ev(1, 1, "I", "2024-01-01T00:00:00")])
    with p.open("a") as fh:
        fh.write("garbage\n")
        fh.write('{"event_id":"b","customer_id":1,"op":"Q","event_ts":"2024-01-01T00:00:00","offset":2}\n')
    r = ingest_file(con, p)
    assert r.events_new == 1 and r.rejected == 2
    assert con.execute("SELECT count(*) FROM rejected_events").fetchone()[0] == 2


def test_affected_keys(con, make_file):
    p = make_file("a.jsonl", [ev(1, 1, "I", "2024-01-01T00:00:00"), ev(2, 5, "I", "2024-01-01T00:00:00")])
    assert ingest_file(con, p).affected_keys == {1, 5}
