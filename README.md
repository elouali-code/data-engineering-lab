# data-engineering-lab
Hands-on study projects in Data Engineering, AI and Cloud — pipelines, ML, infrastructure as code.

Study projects, built with assistance and studied in depth.

Each project folder is self-contained: README (goal, architecture, how to run, interview questions), source, and passing tests.

## Projects

| # | Project | Level | Area | Stack | Summary |
|---|---------|-------|------|-------|---------|
| 01 | [duckdb-medallion-pipeline](01-duckdb-medallion-pipeline) | Intermediate | Data Engineering | Python, DuckDB, SQL, pytest | Bronze/silver/gold batch pipeline with quarantine table and SQL data quality gates. |
| 02 | [churn-model-evaluation](02-churn-model-evaluation) | Intermediate | AI/ML | Python, scikit-learn, pandas, pytest | Churn classifier with baseline, cross-validation, cost-based threshold and calibration. |
| 03 | [cdc-scd2-pipeline](03-cdc-scd2-pipeline) | Advanced | Data Engineering | Python, DuckDB, SQL, pytest | Incremental CDC ingestion maintaining an SCD Type 2 dimension, with late data, dedupe and quality invariants. |
| 04 | [dockerfile-linter](04-dockerfile-linter) | Beginner | Cloud/DevOps | Python, Docker, pytest | Rule-based Dockerfile linter teaching image best practices (pinning, layers, non-root, signals). |
| 05 | [nlp-ticket-classifier](05-nlp-ticket-classifier) | Intermediate | AI/ML | Python, scikit-learn, TF-IDF, pytest | Support-ticket text classifier comparing baseline, linear models and char n-grams, with error analysis. |
| 06 | [streaming-windows-watermarks](06-streaming-windows-watermarks) | Advanced | Data Engineering | Python, pytest | Event-time stream engine with tumbling/sliding/session windows, watermarks, allowed lateness, late-data side output and a batch oracle. |
| 07 | [polars-csv-cleaning](07-polars-csv-cleaning) | Beginner | Data Engineering | Python, Polars, pytest | Dirty customers CSV cleaned with composable Polars steps, a reject table with reasons and median imputation. |
| 08 | [k8s-manifest-policy-checker](08-k8s-manifest-policy-checker) | Intermediate | Cloud/DevOps | Python, PyYAML, Kubernetes, pytest | Renders base + overlay manifests and enforces security, reliability and wiring policies with a CI exit code. |
| 09 | [mlops-drift-registry](09-mlops-drift-registry) | Advanced | AI/ML | Python, scikit-learn, NumPy, pytest | MLOps loop with drift detection (PSI, KS), a model registry with rollback and gated champion/challenger promotion. |
| 10 | [sql-window-functions](10-sql-window-functions) | Beginner | Data Engineering | Python, SQLite, SQL, pytest | Seven window-function exercises (running totals, ranking, LAG, moving average, gaps-and-islands, NTILE) checked against a pure-Python oracle. |
| 11 | [feature-store-point-in-time](11-feature-store-point-in-time) | Intermediate | AI/ML | Python, pandas, scikit-learn, pytest | Mini feature store: feature views with TTL, point-in-time joins vs a leaky join, idempotent online materialization and online/offline parity tests. |
| 12 | [slo-burn-rate-alerting](12-slo-burn-rate-alerting) | Advanced | Cloud/DevOps | Python, Prometheus format, pytest | SLO error budgets with multi-window multi-burn-rate alerts, a counter-reset-safe TSDB, scenario replay and Prometheus rule export. |
| 13 | [data-quality-expectations](13-data-quality-expectations) | Beginner | Data Engineering | Python, pandas, pytest | Mini expectations framework: column checks, error/warn severities, tolerance threshold, CI exit code and quarantine split. |
| 14 | [digits-vision-robustness](14-digits-vision-robustness) | Intermediate | AI/ML | Python, NumPy, scikit-learn, pytest | Classical computer vision on 8x8 digits: from-scratch HOG vs raw pixels, with shift/noise/occlusion robustness curves and augmentation. |
| 15 | [mini-workflow-orchestrator](15-mini-workflow-orchestrator) | Advanced | Data Engineering | Python, SQLite, threads, pytest | Airflow-style core: DAG validation, parallel executor with retries/backoff and trigger rules, SQLite run state, idempotent resume, scheduler with backfill and depends_on_past. |
