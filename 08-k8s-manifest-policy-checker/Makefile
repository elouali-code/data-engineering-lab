.PHONY: install test run run-bad
install:
	pip install -r requirements.txt
test:
	python -m pytest -q
run:
	PYTHONPATH=src python -m k8scheck manifests/base --overlay manifests/overlays/prod --env prod
run-bad:
	PYTHONPATH=src python -m k8scheck manifests/bad --env prod; test $$? -eq 1
