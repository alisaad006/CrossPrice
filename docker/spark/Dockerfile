# syntax=docker/dockerfile:1
# Spark image for CrossPrice jobs (Bronze -> Silver -> Gold).
#
# Official Apache Spark image + the jars the jobs need, baked in once so no
# job ever downloads them at run time:
#   * Iceberg runtime for Spark 4.1      (read/write Iceberg tables)
#   * hadoop-aws + AWS SDK bundle        (s3a:// access to MinIO)
#
# Versions must match each other:
#   Spark 4.1.1 ships Hadoop 3.4.2  -> hadoop-aws 3.4.2 -> AWS SDK bundle 2.29.52
#   Spark 4.1   -> iceberg-spark-runtime-4.1_2.13 (first released in Iceberg 1.11.0)
FROM apache/spark:4.1.1-python3

ARG MAVEN=https://repo1.maven.org/maven2
ARG ICEBERG_VERSION=1.11.0
ARG HADOOP_AWS_VERSION=3.4.2
ARG AWS_SDK_VERSION=2.29.52

USER root

ADD --chmod=644 ${MAVEN}/org/apache/iceberg/iceberg-spark-runtime-4.1_2.13/${ICEBERG_VERSION}/iceberg-spark-runtime-4.1_2.13-${ICEBERG_VERSION}.jar /opt/spark/jars/
ADD --chmod=644 ${MAVEN}/org/apache/hadoop/hadoop-aws/${HADOOP_AWS_VERSION}/hadoop-aws-${HADOOP_AWS_VERSION}.jar /opt/spark/jars/
ADD --chmod=644 ${MAVEN}/software/amazon/awssdk/bundle/${AWS_SDK_VERSION}/bundle-${AWS_SDK_VERSION}.jar /opt/spark/jars/

# Python packages the jobs import (pyspark itself comes with the image).
# tzdata: the image has no system time zone files, and the jobs use Africa/Cairo.
RUN pip3 install --no-cache-dir tzdata \
    || pip3 install --no-cache-dir --break-system-packages tzdata

# Jobs are copied here by scripts/run_spark_job.ps1 / .sh before each run.
RUN mkdir -p /tmp/crossprice && chmod 777 /tmp/crossprice

ENV PYTHONPATH=/tmp/crossprice \
    PYSPARK_PYTHON=python3 \
    TZ=UTC

USER spark
# Not /tmp/crossprice: the run scripts delete and recreate that folder on every run.
WORKDIR /opt/spark/work-dir

# Keep the container running; jobs are started with `docker exec ... spark-submit`.
ENTRYPOINT ["tail", "-f", "/dev/null"]
