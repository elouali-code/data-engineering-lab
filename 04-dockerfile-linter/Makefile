.PHONY: install test lint-good lint-bad

install:
	pip install -r requirements.txt

test:
	python -m pytest -q

lint-good:
	python -m dockerlint examples/Dockerfile.good

lint-bad:
	python -m dockerlint examples/Dockerfile.bad || true
