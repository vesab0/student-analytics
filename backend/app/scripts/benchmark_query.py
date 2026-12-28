"""Times the world and Kosovo comparison three ways: docker compose exec api python -m app.scripts.benchmark_query

1. Calculated from the single answers in pisa_answers, without an index on the question
2. The same query with an index, which is removed again afterwards
3. Read from the benchmarks table that the Spark import fills, which is what the app does

Needs the PISA import to have run. It changes no data.
"""

import asyncio
import statistics

from sqlalchemy import text

from app.db.session import engine

RUNS = 5
RAW = """
    SELECT option_code, 100 * sum(weight) / sum(sum(weight)) OVER () AS share
    FROM pisa_answers WHERE question_id = :question GROUP BY option_code
"""
PRECALCULATED = """
    SELECT option_code, share FROM benchmarks
    WHERE question_id = :question AND population = 'world'
      AND import_run_id = (SELECT max(id) FROM import_runs WHERE status = 'done' AND NOT is_test)
"""
INDEX = "CREATE INDEX bench_pisa_answers ON pisa_answers (question_id) INCLUDE (option_code, weight)"


async def measure(conn, label: str, query: str, question: int) -> float:
    plans = []
    for _ in range(RUNS + 1):
        result = await conn.execute(text(f"EXPLAIN (ANALYZE, FORMAT JSON) {query}"), {"question": question})
        plans.append(result.scalar()[0])
    plans = plans[1:]  # the first run only fills the cache
    milliseconds = statistics.median(p["Execution Time"] for p in plans)
    node, steps = plans[-1]["Plan"], []
    while node:
        steps.append(node["Node Type"])
        node = node.get("Plans", [None])[0]
    print(f"{label:<28}{milliseconds:>10.2f} ms   {' > '.join(steps)}")
    return milliseconds


async def main() -> None:
    # VACUUM cannot run inside a transaction
    async with engine.connect() as conn:
        conn = await conn.execution_options(isolation_level="AUTOCOMMIT")
        await conn.execute(text("VACUUM ANALYZE pisa_answers"))
    async with engine.connect() as conn:
        rows = await conn.scalar(text("SELECT count(*) FROM pisa_answers"))
        question = await conn.scalar(text("SELECT min(question_id) FROM pisa_answers"))
        if question is None:
            raise SystemExit("pisa_answers is empty: run the PISA import first")
        print(f"{rows} rows in pisa_answers, median of {RUNS} runs")
        before = await measure(conn, "Without index", RAW, question)
        await conn.execute(text(INDEX))
        after = await measure(conn, "With index", RAW, question)
        precalculated = await measure(conn, "From the benchmarks table", PRECALCULATED, question)
        await conn.rollback()  # removes the index
    print(f"Index: {before / after:.1f} times faster. Benchmarks table: {before / precalculated:.0f} times faster")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
