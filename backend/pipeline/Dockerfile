FROM eclipse-temurin:21.0.13.1_2-jre AS java

FROM python:3.12-slim

COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH="/opt/java/openjdk/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    POSTGRES_JDBC_JAR=/opt/postgresql.jar
WORKDIR /code

ADD --chmod=644 --checksum=sha256:9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881 \
    https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.15/postgresql-42.7.15.jar /opt/postgresql.jar

COPY requirements.txt .
COPY pipeline/requirements.txt pipeline/requirements.txt
# PySpark starts Java through a script that needs ps
RUN apt-get update && apt-get install -y --no-install-recommends procps && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt -r pipeline/requirements.txt

RUN useradd --create-home appuser
COPY --chown=appuser:appuser . .
USER appuser
