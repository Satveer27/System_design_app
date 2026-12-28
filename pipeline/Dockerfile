# Build from the repository root: the DAGs import backend/app.
FROM apache/airflow:3.4.0-python3.13

# Amazon's certificate authorities for RDS.
ADD --chmod=644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /etc/ssl/certs/rds-global-bundle.pem

RUN pip install --no-cache-dir \
    "asyncpg>=0.32.0" \
    "boto3>=1.35" \
    "httpx>=0.29.0" \
    "pandas>=3.1.2" \
    "pyarrow>=27.0.0" \
    "pydantic-settings>=2.16.3" \
    "scikit-learn>=1.10.0" \
    "scipy>=1.18.1" \
    "sqlalchemy[asyncio]>=2.0.40,<2.1"

ENV AIRFLOW__CORE__EXECUTOR=LocalExecutor \
    AIRFLOW__CORE__LOAD_EXAMPLES=false \
    AIRFLOW__CORE__DAGS_FOLDER=/opt/airflow/pipeline/dags \
    AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=false \
    PYTHONPATH=/opt/airflow/pipeline:/opt/airflow/pipeline/config

COPY backend/app /opt/airflow/pipeline/app
COPY pipeline/config /opt/airflow/pipeline/config
COPY pipeline/dags /opt/airflow/pipeline/dags
COPY pipeline/ml /opt/airflow/pipeline/ml
COPY pipeline/tasks /opt/airflow/pipeline/tasks
