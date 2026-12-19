import pytest

pytest.importorskip("pyreadstat", reason="needs pipeline/requirements.txt")
pytest.importorskip("pandas", reason="needed to write the small test file")

import pandas as pd
import pyarrow.parquet as pq
import pyreadstat

from pipeline.extract import columns, extract


def write_source(path, drop=(), **values):
    """A tiny .sav file with 5 students and one column we do not need."""
    data = {}
    for name, (_, type_) in columns().items():
        data[name] = ["x"] * 5 if str(type_) == "string" else [1.0] * 5
    data |= {"CNTSTUID": [f"0{i}" for i in range(5)], "UNUSED": [1.0] * 5, **values}
    pyreadstat.write_sav(pd.DataFrame(data).drop(columns=list(drop)), path)


def test_extract_keeps_order_and_types_across_chunks(tmp_path):
    write_source(tmp_path / "in.sav", CNTSCHID=["38300170", "", "a", "b", "c"], ST062Q01TA=[1, None, 3, 4, 9])
    assert extract(tmp_path / "in.sav", tmp_path / "out.parquet", chunk_rows=2) == 5
    table = pq.read_table(tmp_path / "out.parquet")
    assert table.num_columns == 40 and "UNUSED" not in table.column_names
    rows = table.to_pydict()
    assert rows["row_number"] == [1, 2, 3, 4, 5]
    assert rows["student_id"] == ["00", "01", "02", "03", "04"]  # still text, zeros kept
    assert rows["school_id"] == ["38300170", None, "a", "b", "c"]
    assert rows["ST062Q01TA"] == [1, None, 3, 4, 9]  # a wrong code is left for Spark to reject


def test_extract_names_missing_columns(tmp_path):
    write_source(tmp_path / "in.sav", drop=["SENWT"])
    with pytest.raises(SystemExit, match="SENWT"):
        extract(tmp_path / "in.sav", tmp_path / "out.parquet")


def test_failed_extract_keeps_the_previous_file(tmp_path):
    target = tmp_path / "out.parquet"
    target.write_text("previous")
    write_source(tmp_path / "in.sav", ST062Q01TA=[1, 2.5, 3, 4, 1])
    with pytest.raises(ValueError):
        extract(tmp_path / "in.sav", target)
    assert target.read_text() == "previous"
