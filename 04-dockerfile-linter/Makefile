.PHONY: install test lint-good lint-bad

install:
	pip install -r requirements.txt

test:
	python -m pytest -q

lint-good:
	PYTHONPATH=src python -m dockerlint examples/Dockerfile.good

lint-bad:
	PYTHONPATH=src python -m dockerlint examples/Dockerfile.bad || true
