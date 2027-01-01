.PHONY: install demo backfill status test all
export PYTHONPATH := src
PY ?= python3
DB ?= .orchestrator.db

install:
	$(PY) -m pip install -r requirements.txt

demo:
	$(PY) -m orchestrator.cli graph
	$(PY) -m orchestrator.cli --db $(DB) run --date 2026-01-01

backfill:
	$(PY) -m orchestrator.cli --db $(DB) backfill --start 2026-01-01 --end 2026-01-05

status:
	$(PY) -m orchestrator.cli --db $(DB) status

test:
	$(PY) -m pytest -q

all: install test demo
