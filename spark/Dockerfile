
FROM apache/spark:3.5.3-scala2.12-java17-python3-ubuntu

USER root

ARG ICEBERG_VERSION=1.6.0

ADD https://repo1.maven.org/maven2/org/apache/iceberg/iceberg-spark-runtime-3.5_2.12/${ICEBERG_VERSION}/iceberg-spark-runtime-3.5_2.12-${ICEBERG_VERSION}.jar /opt/spark/jars/
ADD https://repo1.maven.org/maven2/org/apache/iceberg/iceberg-aws-bundle/${ICEBERG_VERSION}/iceberg-aws-bundle-${ICEBERG_VERSION}.jar /opt/spark/jars/

RUN chmod 644 /opt/spark/jars/iceberg-*.jar \
    && pip3 install --no-cache-dir boto3

USER spark

WORKDIR /workspace

# The job code is mounted read-only, so never try to write .pyc files next to it.
# Unbuffered output keeps `docker compose run` logs live.
ENV PYTHONPATH=/workspace
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
