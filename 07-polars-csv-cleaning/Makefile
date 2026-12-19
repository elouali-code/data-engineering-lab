.PHONY: install test run
install:
	pip install -r requirements.txt
test:
	python -m pytest -q
run:
	PYTHONPATH=src python -m csvclean data/customers_raw.csv --out data/customers_clean.csv --rejects data/customers_rejects.csv
