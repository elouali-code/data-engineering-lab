import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cdc.events import ChangeEvent, write_batch  # noqa: E402
from cdc.store import connect  # noqa: E402


@pytest.fixture
def con():
    c = connect()
    yield c
    c.close()


def ev(n, cid, op, ts, city="Paris", tier="bronze", name="Ann", email="a@x.com"):
    if op == "D":
        name = email = city = tier = None
    return ChangeEvent(f"e{n}", cid, op, datetime.fromisoformat(ts), n, name, email, city, tier)


@pytest.fixture
def make_file(tmp_path):
    def _make(name, events):
        p = tmp_path / name
        write_batch(p, events)
        return p
    return _make
