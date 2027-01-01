from datetime import date

import pytest

from orchestrator import StateStore


@pytest.fixture
def store():
    return StateStore()


D = date(2026, 1, 5)  # a Monday
