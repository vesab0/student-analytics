"""Write a small made-up .sav file with deliberate errors, to show that bad rows are rejected."""
import argparse
from pathlib import Path

import pandas as pd
import pyreadstat

from pipeline.extract import columns

# Row in the file -> reason the import must give
EXPECTED = {
    3: "Student ID already used in row 2",
    6: "Answer 9 does not exist for ST062Q02TA",
    9: "Weight -1.2 is not above 0",
    11: "Only some of the ten maths scores are given",
}
ROWS = 12


def make_test_file(target: Path) -> None:
    data = {name: [1.0] * ROWS for name in columns()}
    for i in range(1, 11):
        data[f"PV{i}MATH"] = [400.0 + i] * ROWS
    data |= {
        "CNT": ["KSV"] * 6 + ["ALB"] * 6,
        "CNTSCHID": ["383001"] * 6 + ["008001"] * 5 + [""],
        "CNTSTUID": [f"T{i}" for i in range(1, ROWS + 1)],
    }
    # Good rows: three Kosovo students never skip and one does. In Albania two of four do
    data["ST062Q01TA"] = [1, 1, 1, 1, 2, 1, 2, 2, 1, 1, 1, 1]
    data["ST034Q01TA"] = [float("nan")] * ROWS
    data["CNTSTUID"][2] = "T2"
    data["ST062Q02TA"][5] = 9.0
    data["SENWT"][8] = -1.2
    data["PV4MATH"][10] = None
    target.parent.mkdir(parents=True, exist_ok=True)
    pyreadstat.write_sav(pd.DataFrame(data), target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    target = parser.parse_args().target
    make_test_file(target)
    print(f"{ROWS} students, {len(EXPECTED)} with errors, written to {target}")
