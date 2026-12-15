.PHONY: install data train evaluate predict test all
export PYTHONPATH := src
PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) -m tickets.generate --rows 3000 --out data/tickets.csv

train:
	$(PY) -m tickets.train --input data/tickets.csv --model models/model.joblib --report reports/metrics.json

evaluate:
	$(PY) -m tickets.evaluate --input data/tickets.csv --model models/model.joblib

predict:
	$(PY) -m tickets.predict "I was charged twice for my subscription this month"

test:
	$(PY) -m pytest -q

all: install data train evaluate test
