.PHONY: install data run test all
export PYTHONPATH := src

PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) -m medallion.generate --rows 5000 --out data/raw_orders.csv

run:
	$(PY) -m medallion.pipeline --input data/raw_orders.csv --db data/warehouse.duckdb

test:
	$(PY) -m pytest -q

all: install data run test
