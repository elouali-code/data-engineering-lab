import json

import pytest

from cdc.events import ChangeEvent, InvalidEvent, read_batch
from conftest import ev


def test_roundtrip(tmp_path, make_file):
    p = make_file("a.jsonl", [ev(1, 1, "I", "2024-01-01T10:00:00")])
    assert list(read_batch(p))[0] == ev(1, 1, "I", "2024-01-01T10:00:00")


def test_unknown_op_rejected():
    with pytest.raises(InvalidEvent):
        ev(1, 1, "I", "2024-01-01T00:00:00").__class__(
            "x", 1, "Z", ev(1, 1, "I", "2024-01-01T00:00:00").event_ts, 1, "n").validate()


def test_insert_requires_name():
    with pytest.raises(InvalidEvent):
        ChangeEvent.from_json(json.dumps(
            {"event_id": "x", "customer_id": 1, "op": "I", "event_ts": "2024-01-01T00:00:00", "offset": 1}))


def test_unexpected_field_rejected():
    with pytest.raises(InvalidEvent):
        ChangeEvent.from_json(json.dumps(
            {"event_id": "x", "customer_id": 1, "op": "D", "event_ts": "2024-01-01T00:00:00",
             "offset": 1, "bogus": 1}))
