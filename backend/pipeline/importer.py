"""Runs the imports that admins start in the app, one at a time."""

import os
import shutil
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import psycopg
from py4j.protocol import Py4JNetworkError

from pipeline.extract import extract
from pipeline.import_pisa import database, run_import, start_spark
from pipeline.make_test_file import make_test_file

UPLOADS = Path(os.environ.get("UPLOAD_DIR", "/code/uploads"))
TEST_SOURCE = "test"
OUT_OF_MEMORY = "The import stopped unexpectedly, possibly because it ran out of memory"
POLL_SECONDS = 3


def work_dir(run_id: int) -> Path:
    return UPLOADS / f"work-{run_id}"


def fail(conn: psycopg.Connection, run_id: int, error: str) -> None:
    conn.execute(
        "UPDATE import_runs SET status = 'failed', finished_at = clock_timestamp(), error = %s "
        "WHERE id = %s AND status <> 'done'",
        [error[:500], run_id],
    )


def cleanup(run_id: int, source: str) -> None:
    shutil.rmtree(work_dir(run_id), ignore_errors=True)
    if source != TEST_SOURCE:
        (UPLOADS / source).unlink(missing_ok=True)


def process(run_id: int) -> None:
    with psycopg.connect(**database(), autocommit=True) as conn:
        source, label, is_test = conn.execute(
            "SELECT source, label, is_test FROM import_runs WHERE id = %s", [run_id]
        ).fetchone()
        work = work_dir(run_id)
        sav = work / "errors.sav" if source == TEST_SOURCE else UPLOADS / source
        try:
            work.mkdir(parents=True, exist_ok=True)
            if source == TEST_SOURCE:
                make_test_file(sav)
            extract(sav, work / "students.parquet")
            spark = start_spark()
            try:
                run_import(spark, work / "students.parquet", label, is_test, run_id)
            finally:
                # If Java was killed, stopping it raises too and would hide the first error.
                with suppress(Exception):
                    spark.stop()
        except (Exception, SystemExit) as e:
            first_line = str(e).strip().partition("\n")[0] or type(e).__name__
            # Losing the connection to Spark's Java process almost always means it was killed for memory.
            lost_spark = isinstance(e, (ConnectionError, Py4JNetworkError))
            fail(conn, run_id, OUT_OF_MEMORY if lost_spark else first_line.replace(str(sav), label))
            raise


def run_next(conn: psycopg.Connection) -> bool:
    row = conn.execute(
        "UPDATE import_runs SET status = 'running', started_at = clock_timestamp() "
        "WHERE id = (SELECT id FROM import_runs WHERE status = 'queued' ORDER BY id LIMIT 1) RETURNING id, source"
    ).fetchone()
    if row is None:
        return False
    run_id, source = row
    # A separate process gives Spark's memory back afterwards, and running out of it does not stop this loop.
    result = subprocess.run([sys.executable, "-m", "pipeline.importer", str(run_id)])
    status, error = conn.execute("SELECT status, error FROM import_runs WHERE id = %s", [run_id]).fetchone()
    if result.returncode != 0 and error is None and status != "done":
        fail(conn, run_id, OUT_OF_MEMORY)
    cleanup(run_id, source)
    return True


def main() -> None:
    with psycopg.connect(**database(), autocommit=True) as conn:
        interrupted = conn.execute(
            "SELECT id, source FROM import_runs WHERE status = 'running' AND source IS NOT NULL"
        ).fetchall()
        for run_id, source in interrupted:
            fail(conn, run_id, "The importer restarted during this import. Start it again")
            cleanup(run_id, source)
        print("Waiting for imports", flush=True)
        while True:
            if not run_next(conn):
                time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        process(int(sys.argv[1]))
    else:
        main()
