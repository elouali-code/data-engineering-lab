.PHONY: install demo test clean
export PYTHONPATH := src
PY ?= python3

install:
	$(PY) -m pip install -r requirements.txt

demo:
	rm -rf registry && $(PY) -m mlops.loop --registry registry --report reports/run.json

test:
	$(PY) -m pytest -q

clean:
	rm -rf registry reports
