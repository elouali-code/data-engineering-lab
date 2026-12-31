.PHONY: install demo test all
export PYTHONPATH := src
PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

demo:
	$(PY) -m vision.demo

test:
	$(PY) -m pytest -q

all: install demo test
