.PHONY: install demo test all clean
export PYTHONPATH := src

PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

demo:
	$(PY) -m cdc.cli demo --workdir data/demo

test:
	$(PY) -m pytest -q

clean:
	rm -rf data/demo

all: install test demo
