.PHONY: install demo test all
export PYTHONPATH := src
PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

demo:
	$(PY) -m slo.cli --scenario outage
	$(PY) -m slo.cli --scenario slow-burn
	$(PY) -m slo.cli --scenario blip

test:
	$(PY) -m pytest -q

all: install demo test
