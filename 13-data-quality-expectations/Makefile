.PHONY: install test run
install:
	pip install -r requirements.txt
test:
	python -m pytest -q
run:
	PYTHONPATH=src python -m dqx data/orders.csv
