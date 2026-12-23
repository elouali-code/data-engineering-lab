.PHONY: install data test run
install:
	pip install -r requirements.txt
data:
	PYTHONPATH=src python -m windowlab.generate data/orders.csv
test:
	python -m pytest -q
run:
	PYTHONPATH=src python -m windowlab all
