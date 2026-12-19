"""Step 1 of the import: copy the columns we need from the PISA .sav file to Parquet.

Spark cannot read SPSS files. Nothing is judged or removed here: Spark validates the rows,
and row_number lets it say which row of the source file was rejected.
"""
import argparse
import json
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pyreadstat

QUESTIONS = Path(__file__).parent.parent / "app/scripts/questions.json"
CHUNK_ROWS = 50_000


def columns() -> dict[str, tuple[str, pa.DataType]]:
    """Source column -> our name and type."""
    bank = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    return {
        "CNT": ("country", pa.string()),
        "CNTSCHID": ("school_id", pa.string()),
        "CNTSTUID": ("student_id", pa.string()),
        "ST004D01T": ("gender", pa.int16()),
        "SENWT": ("weight", pa.float64()),
        **{f"PV{i}MATH": (f"pv{i}_math", pa.float64()) for i in range(1, 11)},
        **{q["pisa_code"]: (q["pisa_code"], pa.int16()) for q in bank},
    }


def to_arrow(values, type_: pa.DataType) -> pa.Array:
    if pa.types.is_string(type_):
        # SPSS pads text with spaces and has no empty value for it
        return pa.array([v.strip() or None if isinstance(v, str) else None for v in values], type_)
    # from_pandas turns NaN into null. The cast fails on a code like 2.5 instead of rounding it
    return pa.array(values, from_pandas=True).cast(type_)


def extract(source: Path, target: Path, chunk_rows: int = CHUNK_ROWS) -> int:
    wanted = columns()
    _, meta = pyreadstat.read_sav(source, metadataonly=True)
    missing = [c for c in wanted if c not in meta.column_names]
    if missing:
        raise SystemExit(f"Columns missing from {source}: {', '.join(missing)}")

    schema = pa.schema([("row_number", pa.int32()), *wanted.values()])
    partial = target.with_name(target.name + ".partial")
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = 0
    with pq.ParquetWriter(partial, schema) as writer:
        while rows < meta.number_rows:
            data, _ = pyreadstat.read_sav(
                source, usecols=list(wanted), row_offset=rows, row_limit=chunk_rows, output_format="dict"
            )
            size = len(data["CNT"])
            if size == 0:
                break
            numbers = pa.array(range(rows + 1, rows + size + 1), pa.int32())
            arrays = [to_arrow(data[source_name], type_) for source_name, (_, type_) in wanted.items()]
            writer.write_table(pa.Table.from_arrays([numbers, *arrays], schema=schema))
            rows += size
    if rows != meta.number_rows:
        partial.unlink()
        raise SystemExit(f"Read {rows} rows, but the file says it has {meta.number_rows}")
    # A failed run never leaves a half-written file under the real name
    partial.replace(target)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    rows = extract(args.source, args.target)
    print(f"{rows:,} students written to {args.target} in {time.perf_counter() - started:.0f} s")


if __name__ == "__main__":
    main()
