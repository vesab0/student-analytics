"""Step 2 of the import: validate, transform and aggregate with Spark, then load PostgreSQL.

Students and answers first go to staging tables. One transaction then replaces the old data,
so the app never sees a half-finished import, and running it twice gives the same result.
"""
import argparse
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import psycopg
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

REPLAY_SCHOOL = "38300170"
LEVEL_2 = 420.07
SCORES = [f"pv{i}_math" for i in range(1, 11)]
STUDENT_COLUMNS = ["student_id", "school_id", "country", "gender", "weight", *SCORES]
# Kosovo and enough nearby countries for about 2 million answers, for the performance test.
# The averages always use every country.
STORED_COUNTRIES = ["KSV", "ALB", "BGR", "GRC", "HRV", "HUN", "ITA", "MKD", "MNE", "ROU", "SRB", "SVN", "TUR"]
# Published results: maths average and percentage below Level 2
PUBLISHED = {"world": (429, 50), "kosovo": (350, 85)}
IMPORT_LOCK = 2025


@dataclass
class Question:
    id: int
    code: str
    options: list[int]


def database() -> dict[str, str]:
    env = os.environ
    return {
        "host": env.get("POSTGRES_HOST", "db"),
        "port": env.get("POSTGRES_PORT", "5432"),
        "dbname": env["POSTGRES_DB"],
        "user": env["POSTGRES_USER"],
        "password": env["POSTGRES_PASSWORD"],
    }


def write_table(df: DataFrame, table: str, mode: str) -> None:
    db = database()
    (
        df.write.format("jdbc")
        .option("url", f"jdbc:postgresql://{db['host']}:{db['port']}/{db['dbname']}?reWriteBatchedInserts=true")
        .option("driver", "org.postgresql.Driver")
        .option("user", db["user"])
        .option("password", db["password"])
        .option("dbtable", table)
        .option("batchsize", 5000)
        .mode(mode)
        .save()
    )


def start_spark() -> SparkSession:
    spark = (
        SparkSession.builder.appName("pisa-import")
        .master(os.environ.get("SPARK_MASTER", "local[4]"))
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "2g"))
        .config("spark.driver.extraClassPath", os.environ["POSTGRES_JDBC_JAR"])
        .config("spark.sql.shuffle.partitions", 8)
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def load_bank(conn: psycopg.Connection) -> list[Question]:
    rows = conn.execute(
        "SELECT q.id, q.pisa_code, array_agg(o.code ORDER BY o.position) FROM questions q "
        "JOIN question_options o ON o.question_id = q.id GROUP BY q.id ORDER BY q.id"
    ).fetchall()
    if not rows:
        raise SystemExit("The question bank is empty. Run: python -m app.scripts.seed_questions")
    return [Question(*row) for row in rows]


def validate(df: DataFrame, bank: list[Question]) -> DataFrame:
    """Add a `reason` column: NULL for a good row, otherwise everything that is wrong with it."""
    first_row = F.min("row_number").over(Window.partitionBy("student_id"))
    given = sum(F.col(s).isNotNull().cast("int") for s in SCORES)
    checks = [
        F.when(F.col("student_id").isNull(), F.lit("Student ID is missing")),
        F.when(
            F.col("student_id").isNotNull() & (F.col("row_number") > F.col("first_row")),
            F.concat(F.lit("Student ID already used in row "), "first_row"),
        ),
        F.when(F.col("country").isNull(), F.lit("Country is missing")),
        F.when(F.col("weight").isNull(), F.lit("Weight is missing")),
        F.when(F.col("weight") <= 0, F.concat(F.lit("Weight "), "weight", F.lit(" is not above 0"))),
        F.when(~given.isin(0, len(SCORES)), F.lit("Only some of the ten maths scores are given")),
        *(
            F.when(~F.col(s).between(0, 1000), F.concat(F.lit("Score "), s, F.lit(f" in {s} is not between 0 and 1000")))
            for s in SCORES
        ),
        *(
            F.when(~F.col(q.code).isin(q.options), F.concat(F.lit("Answer "), q.code, F.lit(f" does not exist for {q.code}")))
            for q in bank
        ),
    ]
    reason = F.substring(F.concat_ws("; ", *checks), 1, 300)
    return (
        df.withColumn("first_row", first_row)
        .withColumn("reason", reason)
        .withColumn("reason", F.when(F.col("reason") != "", F.col("reason")))
        .drop("first_row")
    )


def to_answers(students: DataFrame, bank: list[Question]) -> DataFrame:
    """One wide row per student becomes one row per answer. Blank answers are left out."""
    pairs = ", ".join(f"{q.id}, `{q.code}`" for q in bank)
    return students.select(
        "student_id",
        "school_id",
        "country",
        "weight",
        F.expr(f"stack({len(bank)}, {pairs}) AS (question_id, option_code)"),
    ).where("option_code IS NOT NULL")


def weighted_shares(answers: DataFrame, bank: list[Question]) -> DataFrame:
    """Percentage of each answer per question, for the world and for Kosovo.

    The weights of every country add up to the same total, so each country counts equally.
    The replay school is left out, or the demo would compare it with itself.
    """
    compared = answers.where(~F.col("school_id").eqNullSafe(REPLAY_SCHOOL))
    counted = (
        compared.withColumn("population", F.explode(F.expr("IF(country = 'KSV', array('world','kosovo'), array('world'))")))
        .groupBy("population", "question_id", "option_code")
        .agg(F.sum("weight").alias("weight"), F.count("*").alias("answers"))
    )
    # Options nobody chose get a share of 0 instead of being absent
    options = ", ".join(f"({q.id}, {o}S)" for q in bank for o in q.options)
    every_option = answers.sparkSession.sql(f"SELECT * FROM VALUES {options} AS t(question_id, option_code)")
    asked = counted.select("population", "question_id").distinct()
    total = F.sum("weight").over(Window.partitionBy("population", "question_id"))
    return (
        asked.join(every_option, "question_id")
        .join(counted, ["population", "question_id", "option_code"], "left")
        .fillna(0, ["weight", "answers"])
        # Spark adds in a different order each run, so the last digits vary without rounding
        .withColumn("share", F.round(100 * F.col("weight") / total, 6))
        .select("population", "question_id", "option_code", "share", F.col("answers").cast("int"))
    )


def maths_results(students: DataFrame) -> dict[str, tuple[float, float]]:
    """Average and percentage below Level 2. Calculated with each of the ten scores, then averaged."""

    def average(values) -> F.Column:
        return sum(F.sum(v * F.col("weight")) for v in values) / (len(SCORES) * F.sum("weight"))

    tested = students.where(F.col(SCORES[0]).isNotNull())
    results = {}
    for name, group in {"world": tested, "kosovo": tested.where("country = 'KSV'")}.items():
        row = group.agg(
            average([F.col(s) for s in SCORES]).alias("mean"),
            average([(F.col(s) < LEVEL_2).cast("int") for s in SCORES]).alias("below"),
        ).first()
        if row["mean"] is not None:
            results[name] = (row["mean"], 100 * row["below"])
    return results


def check_published(results: dict[str, tuple[float, float]]) -> None:
    for name, expected in PUBLISHED.items():
        found = tuple(round(x) for x in results.get(name, ()))
        if found != expected:
            raise RuntimeError(f"Maths results for {name} are {found}, but the published ones are {expected}")


def quality(checked: DataFrame, bank: list[Question]) -> dict[str, int]:
    """All counts in one pass. Everything except `read` and `rejected` is about accepted rows."""
    good = F.col("reason").isNull()
    answered = sum(F.col(q.code).isNotNull().cast("int") for q in bank)

    def count(condition) -> F.Column:
        return F.count(F.when(good & condition, 1))

    row = checked.agg(
        F.count("*").alias("read"),
        F.count("reason").alias("rejected"),
        F.coalesce(F.sum(F.when(good, answered)), F.lit(0)).alias("answers"),
        count(answered == 0).alias("no_answers"),
        count(F.col("school_id").isNull()).alias("no_school"),
        count(F.col(SCORES[0]).isNull()).alias("no_maths"),
        count(F.col("gender").isNull()).alias("no_gender"),
        count(F.col("school_id") == REPLAY_SCHOOL).alias("replay"),
        count(F.col("country").isin(STORED_COUNTRIES)).alias("stored"),
    ).first()
    return row.asDict()


def issues(q: dict[str, int], questions: int) -> list[dict]:
    blank = (q["read"] - q["rejected"]) * questions - q["answers"]
    found = [
        ("Question left blank", blank, "answers", "Left out of that question's share"),
        ("No answer to any question in the bank", q["no_answers"], "students", "Test score kept, left out of the answers"),
        ("No school ID", q["no_school"], "students", "Used for averages, left out of model training"),
        ("No maths score", q["no_maths"], "students", "Answers kept, left out of score calculations"),
        ("No gender", q["no_gender"], "students", "Kept. Cannot be used to compare results by gender"),
        ("Replay school", q["replay"], "students", "Left out of the world and Kosovo shares"),
    ]
    return [dict(zip(("problem", "count", "unit", "handling"), f)) for f in found if f[1]]


def publish(conn: psycopg.Connection, run_id: int, q: dict[str, int], found: list[dict], is_test: bool) -> None:
    """Make the new data visible, all at once."""
    with conn.transaction():
        conn.execute(
            "INSERT INTO benchmarks (import_run_id, population, question_id, option_code, share, answers) "
            "SELECT %s, population, question_id, option_code, share, answers FROM staging.benchmarks",
            [run_id],
        )
        if not is_test:
            columns = ", ".join(STUDENT_COLUMNS)
            conn.execute("TRUNCATE pisa_answers, pisa_students")
            conn.execute(f"INSERT INTO pisa_students ({columns}) SELECT {columns} FROM staging.pisa_students")
            conn.execute(
                "INSERT INTO pisa_answers (student_id, question_id, option_code, weight) "
                "SELECT student_id, question_id, option_code, weight FROM staging.pisa_answers"
            )
        # now() would give the time this transaction began, leaving out the load itself
        conn.execute(
            "UPDATE import_runs SET status = 'done', finished_at = clock_timestamp(), rows_read = %s, rows_saved = %s, "
            "rows_rejected = %s, answers_saved = %s, issues = %s WHERE id = %s",
            [q["read"], q["read"] - q["rejected"], q["rejected"], q["answers"], json.dumps(found), run_id],
        )
        conn.execute("DROP SCHEMA staging CASCADE")


def run_import(spark: SparkSession, source: Path, label: str, is_test: bool = False) -> int:
    started = time.perf_counter()
    with psycopg.connect(**database(), autocommit=True) as conn:
        if not conn.execute("SELECT pg_try_advisory_lock(%s)", [IMPORT_LOCK]).fetchone()[0]:
            raise SystemExit("Another import is running")
        bank = load_bank(conn)
        run_id = conn.execute(
            "INSERT INTO import_runs (label, is_test) VALUES (%s, %s) RETURNING id", [label, is_test]
        ).fetchone()[0]
        checked = validate(spark.read.parquet(str(source)), bank).persist()
        try:
            conn.execute("DROP SCHEMA IF EXISTS staging CASCADE")
            conn.execute("CREATE SCHEMA staging")
            counts = quality(checked, bank)
            print(f"Read {counts['read']:,} students, rejected {counts['rejected']:,}, {counts['answers']:,} answers")
            rejected = checked.where("reason IS NOT NULL")
            write_table(
                rejected.select(F.lit(run_id).alias("import_run_id"), "row_number", "reason"), "rejected_rows", "append"
            )
            students = checked.where("reason IS NULL").drop("reason")
            results = maths_results(students)
            for name, (mean, below) in results.items():
                print(f"Maths, {name}: average {mean:.1f}, below Level 2 {below:.1f}%")
            if not is_test:
                check_published(results)
            answers = to_answers(students, bank)
            write_table(weighted_shares(answers, bank), "staging.benchmarks", "overwrite")
            if not is_test:
                stored = F.col("country").isin(STORED_COUNTRIES)
                write_table(students.where(stored).select(STUDENT_COLUMNS), "staging.pisa_students", "overwrite")
                write_table(
                    answers.where(stored).select("student_id", "question_id", "option_code", "weight"),
                    "staging.pisa_answers",
                    "overwrite",
                )
                print(f"Storing the rows of {counts['stored']:,} students from {len(STORED_COUNTRIES)} countries")
            publish(conn, run_id, counts, issues(counts, len(bank)), is_test)
        except BaseException:
            conn.execute("UPDATE import_runs SET status = 'failed', finished_at = now() WHERE id = %s", [run_id])
            raise
        finally:
            checked.unpersist()
    print(f"Import run {run_id} done in {time.perf_counter() - started:.0f} s")
    return run_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Parquet file written by pipeline.extract")
    parser.add_argument("--label", default="PISA 2025 student file")
    parser.add_argument("--test", action="store_true", help="save only the report and shares, keep the stored students")
    args = parser.parse_args()
    spark = start_spark()
    try:
        run_import(spark, args.source, args.label, args.test)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
