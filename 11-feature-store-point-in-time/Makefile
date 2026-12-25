.PHONY: install data demo test all
export PYTHONPATH := src
PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) -m featurestore.generate --users 600 --out data

demo:
	$(PY) -m featurestore.demo --data data

test:
	$(PY) -m pytest -q

all: install data demo test
