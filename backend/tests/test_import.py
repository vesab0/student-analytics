import os
import shutil

import pytest

pytest.importorskip("pyspark", reason="needs pipeline/requirements.txt")
if not (shutil.which("java") or os.environ.get("JAVA_HOME")) or "POSTGRES_JDBC_JAR" not in os.environ:
    pytest.skip("needs Java and POSTGRES_JDBC_JAR", allow_module_level=True)

import psycopg

from app.scripts import seed_questions
from pipeline import importer
from pipeline.extract import extract
from pipeline.import_pisa import check_published, database, run_import, start_spark
from pipeline.make_test_file import EXPECTED, make_test_file


@pytest.fixture(scope="module")
def spark():
    session = start_spark()
    yield session
    session.stop()


@pytest.fixture
async def test_file(tmp_path):
    await seed_questions.main()
    make_test_file(tmp_path / "in.sav")
    extract(tmp_path / "in.sav", tmp_path / "in.parquet")
    return tmp_path / "in.parquet"


@pytest.fixture
def conn():
    with psycopg.connect(**database(), autocommit=True) as connection:
        yield connection
        connection.execute("DELETE FROM import_runs WHERE label LIKE 'pytest%'")


async def test_bad_rows_are_rejected_and_the_rest_is_counted(spark, conn, test_file):
    stored = conn.execute("SELECT count(*) FROM pisa_students").fetchone()
    run = run_import(spark, test_file, "pytest import", is_test=True)

    rejected = conn.execute("SELECT row_number, reason FROM rejected_rows WHERE import_run_id = %s", [run]).fetchall()
    assert dict(rejected) == EXPECTED and len(rejected) == len(EXPECTED)

    report = conn.execute(
        "SELECT status, rows_read, rows_saved, rows_rejected, answers_saved, issues FROM import_runs WHERE id = %s", [run]
    ).fetchone()
    assert report[:5] == ("done", 12, 8, 4, 8 * 23)
    assert {i["problem"]: i["count"] for i in report[5]} == {"Question left blank": 8, "No school ID": 1}

    shares = conn.execute(
        "SELECT population, option_code, share, answers FROM benchmarks b JOIN questions q ON q.id = b.question_id "
        "WHERE import_run_id = %s AND pisa_code = 'ST062Q01TA' ORDER BY 1, 2",
        [run],
    ).fetchall()
    assert shares == [
        ("kosovo", 1, 75, 3), ("kosovo", 2, 25, 1), ("kosovo", 3, 0, 0), ("kosovo", 4, 0, 0),
        ("world", 1, 62.5, 5), ("world", 2, 37.5, 3), ("world", 3, 0, 0), ("world", 4, 0, 0),
    ]
    blank = conn.execute(
        "SELECT count(*) FROM benchmarks b JOIN questions q ON q.id = b.question_id "
        "WHERE import_run_id = %s AND pisa_code = 'ST034Q01TA'",
        [run],
    ).fetchone()
    assert blank == (0,)
    assert conn.execute("SELECT count(*) FROM pisa_students").fetchone() == stored


async def test_file_that_is_not_the_real_one_fails_and_changes_nothing(spark, conn, test_file):
    before = conn.execute("SELECT count(*) FROM pisa_students").fetchone()
    with pytest.raises(RuntimeError, match="published"):
        run_import(spark, test_file, "pytest wrong file")
    status, error = conn.execute("SELECT status, error FROM import_runs WHERE label = 'pytest wrong file'").fetchone()
    assert status == "failed" and "published" in error
    assert conn.execute("SELECT count(*) FROM pisa_students").fetchone() == before
    assert conn.execute("SELECT count(*) FROM benchmarks b JOIN import_runs r ON r.id = b.import_run_id WHERE r.label = 'pytest wrong file'").fetchone() == (0,)


def test_published_numbers_accept_rounding():
    check_published({"world": (429.1, 50.3), "kosovo": (350.4, 85.0)})
    with pytest.raises(RuntimeError, match="kosovo"):
        check_published({"world": (429.1, 50.3), "kosovo": (390.0, 70.0)})


async def test_importer_runs_queued_imports_and_records_why_one_failed(conn, tmp_path, monkeypatch):
    await seed_questions.main()
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(importer, "UPLOADS", tmp_path)
    (tmp_path / "bad.sav").write_bytes(b"not an SPSS file")
    queue = "INSERT INTO import_runs (label, is_test, source, status) VALUES (%s, %s, %s, 'queued') RETURNING id"
    good = conn.execute(queue, ["pytest queued test", True, "test"]).fetchone()[0]
    bad = conn.execute(queue, ["pytest queued bad", False, "bad.sav"]).fetchone()[0]

    while importer.run_next(conn):
        pass

    result = "SELECT status, rows_rejected, error FROM import_runs WHERE id = %s"
    assert conn.execute(result, [good]).fetchone() == ("done", len(EXPECTED), None)
    status, _, error = conn.execute(result, [bad]).fetchone()
    assert status == "failed" and error
    assert not list(tmp_path.iterdir())
