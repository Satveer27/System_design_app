"""Exits with an error if any DAG file fails to import. Run in the Airflow image."""

import sys

from airflow.dag_processing.dagbag import DagBag

import_errors = DagBag("/opt/airflow/pipeline/dags").import_errors
for path, error in import_errors.items():
    print(f"{path}: {error}", file=sys.stderr)
sys.exit(1 if import_errors else 0)
