import pytest

from streamwin.windows import Session, Sliding, Tumbling


def test_tumbling_assigns_one_half_open_window():
    t = Tumbling(10)
    assert t.assign(0) == [(0, 10)]
    assert t.assign(9.999) == [(0, 10)]
    assert t.assign(10) == [(10, 20)]


def test_sliding_assigns_size_over_slide_windows():
    s = Sliding(30, 10)
    assert s.assign(25) == [(0, 30), (10, 40), (20, 50)]
    assert all(a <= 25 < b for a, b in s.assign(25))


def test_sliding_rejects_bad_params():
    with pytest.raises(ValueError):
        Sliding(10, 20)


def test_session_initial_window():
    assert Session(5).initial(3) == (3, 8)
