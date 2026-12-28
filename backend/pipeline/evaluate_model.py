"""How good is the maths estimate? Trains it again from the extract and tests it on Kosovo.

    pip install -r pipeline/requirements-ml.txt
    python -m pipeline.evaluate_model data/pisa/students.parquet data/pisa/evaluation.json

Trained on the other countries, then adjusted on Kosovo. Every Kosovo student is tested
by a model whose adjustment did not see their school.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold

APP = Path(__file__).parent.parent / "app"
MODEL = json.loads((APP / "analysis/model.json").read_text(encoding="utf-8"))
BANK = {q["pisa_code"]: q for q in json.loads((APP / "scripts/questions.json").read_text(encoding="utf-8"))}
TEMPLATE = MODEL["template"]
REPLAY = "38300170"
LEVEL_2 = 420.07
PV = [f"pv{i}_math" for i in range(1, 11)]
TRAIN_PV = PV[:5]


def one_hot(group: pd.DataFrame) -> np.ndarray:
    columns = []
    for code in TEMPLATE:
        values = group[code].to_numpy(dtype="float64", na_value=np.nan)
        columns.append(np.isnan(values))
        columns += [values == option for option in MODEL["questions"][code]["codes"]]
    return np.column_stack(columns).astype("float32")


def usable(group: pd.DataFrame) -> pd.DataFrame:
    answered = group[TEMPLATE].notna().sum(axis=1) >= len(TEMPLATE) / 2
    return group[answered & group.pv1_math.notna()]


def logistic(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    X = one_hot(train)
    fitted = [
        LogisticRegression(solver="newton-cholesky").fit(X, train[p] < LEVEL_2, sample_weight=train.weight)
        for p in TRAIN_PV
    ]
    return one_hot(test) @ np.mean([m.coef_[0] for m in fitted], axis=0)


def boosting(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    X = train[TEMPLATE].to_numpy(dtype="float64", na_value=np.nan)
    T = test[TEMPLATE].to_numpy(dtype="float64", na_value=np.nan)
    fitted = [
        HistGradientBoostingClassifier(random_state=0).fit(X, train[p] < LEVEL_2, sample_weight=train.weight)
        for p in TRAIN_PV
    ]
    return np.mean([m.decision_function(T) for m in fitted], axis=0)


def adjust(score: np.ndarray, truths: list[np.ndarray], schools: np.ndarray) -> np.ndarray:
    """Platt scaling, fitted on other schools than the ones it is used on."""
    out = np.zeros(len(score))
    for train, test in GroupKFold(5).split(score, groups=schools):
        fitted = [LogisticRegression().fit(score[train, None], y[train]) for y in truths]
        slope = np.mean([m.coef_[0, 0] for m in fitted])
        intercept = np.mean([m.intercept_[0] for m in fitted])
        out[test] = 1 / (1 + np.exp(-(slope * score[test] + intercept)))
    return out


def measures(predicted: np.ndarray, truths: list[np.ndarray], schools: np.ndarray) -> dict:
    """Each of the ten maths scores is evaluated on its own, then the results are averaged."""
    flagged = predicted >= 0.5
    table = np.mean(
        [[(y & flagged).sum(), (~y & flagged).sum(), (y & ~flagged).sum(), (~y & ~flagged).sum()] for y in truths],
        axis=0,
    )
    tp, fp, fn, tn = table
    by_school = pd.DataFrame({"school": schools, "p": predicted, "y": np.mean(truths, axis=0)})
    by_school = by_school.groupby("school").agg(p=("p", "mean"), y=("y", "mean"), n=("y", "size"))
    by_school = by_school[by_school.n >= 15]
    bins = np.minimum((predicted * 10).astype(int), 9)
    actual = np.mean(truths, axis=0)
    return {
        "students": len(predicted),
        "actual_share": round(float(actual.mean()), 3),
        "predicted_share": round(float(predicted.mean()), 3),
        "auc": round(float(np.mean([roc_auc_score(y, predicted) for y in truths])), 3),
        "brier": round(float(np.mean([brier_score_loss(y, predicted) for y in truths])), 3),
        "accuracy": round(float((tp + tn) / len(predicted)), 3),
        "precision": round(float(tp / (tp + fp)), 3),
        "recall": round(float(tp / (tp + fn)), 3),
        "confusion": {"true_below": round(float(tp)), "false_below": round(float(fp)),
                      "missed_below": round(float(fn)), "true_above": round(float(tn))},
        "school_error": round(float((by_school.p - by_school.y).abs().mean()), 3),
        "schools": len(by_school),
        "calibration": [
            {"predicted": round(float(predicted[bins == b].mean()), 3),
             "actual": round(float(actual[bins == b].mean()), 3), "students": int((bins == b).sum())}
            for b in range(10) if (bins == b).any()
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extract", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()

    students = pd.read_parquet(args.extract, columns=["country", "school_id", "gender", "weight", *PV, *TEMPLATE])
    students = students[students.school_id != REPLAY]
    # Countries that were not asked one of the questions cannot teach the model
    asked = students.groupby("country")[TEMPLATE].count().min(axis=1)
    train = usable(students[(students.country != "KSV") & students.country.isin(asked[asked > 0].index)])
    kosovo = usable(students[students.country == "KSV"])
    truths = [(kosovo[p] < LEVEL_2).to_numpy() for p in PV]
    schools = kosovo.school_id.to_numpy()

    report = {"trained_on": len(train), "questions": len(TEMPLATE)}
    weights = logistic(train, kosovo)
    # The app's weights are centred per question, so its scores differ from these by a constant
    app_score = sum(
        np.select(
            [kosovo[c].fillna(-1).to_numpy() == o for o in MODEL["questions"][c]["codes"]],
            MODEL["model"]["weights"][c]["options"],
            MODEL["model"]["weights"][c]["blank"],
        )
        for c in TEMPLATE
    )
    report["largest_difference_from_app_model"] = round(float(np.ptp(weights - app_score)), 3)

    for name, score in (("logistic_regression", weights), ("gradient_boosting", boosting(train, kosovo))):
        predicted = adjust(score, truths, schools)
        report[name] = measures(predicted, truths, schools)
        report[name]["by_gender"] = {}
        for code in sorted(kosovo.gender.dropna().unique()):
            chosen = (kosovo.gender == code).fillna(False).to_numpy(dtype=bool)
            part = measures(predicted[chosen], [y[chosen] for y in truths], schools[chosen])
            report[name]["by_gender"][str(int(code))] = {
                k: part[k] for k in ("students", "actual_share", "predicted_share", "auc", "recall", "precision")
            }
    # What always answering with Kosovo's own share would give, to compare with
    share = np.full(len(kosovo), np.mean(truths))
    baseline = measures(share, truths, schools)
    report["always_kosovo_average"] = {k: baseline[k] for k in ("brier", "school_error")}

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
