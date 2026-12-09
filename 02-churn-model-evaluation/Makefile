.PHONY: install data train evaluate test all
export PYTHONPATH := src
PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) -m churn.generate --rows 6000 --out data/customers.csv

train:
	$(PY) -m churn.train --input data/customers.csv --model models/model.joblib --report reports/metrics.json

evaluate:
	$(PY) -m churn.evaluate --input data/customers.csv --model models/model.joblib

test:
	$(PY) -m pytest -q

all: install data train evaluate test
