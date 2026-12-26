"""The numbers in a teacher's report. No database here: the same input always gives the same output.

This is a port of frontend/src/demo/report.ts, and both must give the same numbers.
The model and profiles in model.json come from frontend/scripts/build-demo-data.py.
"""
import json
import math
from dataclasses import dataclass
from pathlib import Path

MIN_ANSWERS = 5
MIN_MODEL_QUESTIONS = 10

DATA = json.loads(Path(__file__).with_name("model.json").read_text(encoding="utf-8"))
TEMPLATE: list[str] = DATA["template"]

PROFILES = (
    ("Disconnected", "Less likely to feel they belong or feel safe, more likely to feel lonely"),
    ("Settled, often uses AI", "Rarely skips, feels they belong, uses AI chatbots a lot"),
    ("Settled, rarely uses AI", "Rarely skips, feels they belong, hardly uses AI chatbots"),
    ("Often absent", "Skips classes or whole days much more often than others"),
)

# The question each "What if" slider moves, and the questions that change with it
FOCUS_QUESTIONS = {
    "skipping": ("ST062Q02TA", ["ST062Q01TA", "ST062Q02TA"]),
    "lateness": ("ST062Q03TA", ["ST062Q03TA"]),
    "phones": ("ST322Q01JA", ["ST322Q01JA"]),
}

# One student's answers: PISA code -> answer code
Answers = dict[str, int]


@dataclass
class QuestionInfo:
    code: str
    topic: str
    measure: str
    worse_when: str | None
    options: list[tuple[int, str]]  # answer code and label, in order
    counted: set[int]  # the answers that make up the share


def margin(hits: int, n: int) -> tuple[float, float]:
    """95% Wilson interval of a share, in percent."""
    z = 1.96
    p = hits / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * max(0.0, mid - half), 100 * min(1.0, mid + half)


def verdict(worse_when: str | None, low: float, high: float, world: float) -> str:
    if low <= world <= high:
        return "same"
    if not worse_when:
        return "different"
    return "worse" if (low > world) == (worse_when == "high") else "better"


def share(question: QuestionInfo, subs: list[Answers]) -> tuple[int, int, float]:
    """How many answered, how many of those are counted, and the percentage."""
    given = [s[question.code] for s in subs if question.code in s]
    hits = sum(a in question.counted for a in given)
    return len(given), hits, 100 * hits / len(given) if given else 0.0


def results(
    questions: list[QuestionInfo],
    subs: list[Answers],
    benchmarks: dict[str, dict[str, dict[int, float]]],  # population -> code -> answer -> percent
    previous: list[Answers] | None,
) -> list[dict]:
    out = []
    for q in questions:
        world, kosovo = benchmarks["world"].get(q.code), benchmarks["kosovo"].get(q.code)
        n, hits, pct = share(q, subs)
        # A question only a few answered stays hidden, or those students could be recognised
        if n < MIN_ANSWERS or world is None or kosovo is None:
            continue
        low, high = margin(hits, n)
        world_share = sum(world.get(code, 0) for code in q.counted)
        before = share(q, previous) if previous is not None else None
        out.append(
            {
                "code": q.code,
                "topic": q.topic,
                "measure": q.measure,
                "answered": n,
                "share": pct,
                "low": low,
                "high": high,
                "world": world_share,
                "kosovo": sum(kosovo.get(code, 0) for code in q.counted),
                "previous": before[2] if before and before[0] >= MIN_ANSWERS else None,
                "verdict": verdict(q.worse_when, low, high, world_share),
                "options": [
                    {"label": label, "count": sum(s.get(q.code) == code for s in subs), "world": world.get(code, 0)}
                    for code, label in q.options
                ],
            }
        )
    return out


# ---------- maths estimate and profiles, from the ready-made questions ----------


def model_questions(asked: list[str]) -> list[str]:
    return [code for code in TEMPLATE if code in asked]


def effect(code: str, answers: Answers) -> float:
    weights = DATA["model"]["weights"][code]
    if code not in answers:
        return weights["blank"]
    return weights["options"][DATA["questions"][code]["codes"].index(answers[code])]


def probability(total: float) -> float:
    return 1 / (1 + math.exp(-(DATA["model"]["slope"] * total + DATA["model"]["intercept"])))


def good_effect(q: QuestionInfo) -> float:
    """The average effect of the answers that are not a problem, weighted as the world gives them."""
    data, weights = DATA["questions"][q.code], DATA["model"]["weights"][q.code]["options"]
    good = [
        (data["world"][i], weights[i])
        for i, code in enumerate(data["codes"])
        if (code in q.counted) == (q.worse_when == "low")
    ]
    return sum(w * e for w, e in good) / sum(w for w, _ in good)


def estimate(
    asked: list[str], subs: list[Answers], questions: dict[str, QuestionInfo], targets: dict[str, float]
) -> float:
    """Estimated percentage below the basic maths level, if the class reached the targets."""
    changed: dict[str, float] = {}
    for focus, target in targets.items():
        main, affected = FOCUS_QUESTIONS[focus]
        if main not in questions:
            continue
        now = share(questions[main], subs)[2]
        if questions[main].worse_when == "high":
            part = 1 - target / now if now else 0
        else:
            part = (target - now) / (100 - now) if now < 100 else 0
        for code in affected:
            changed[code] = min(1.0, max(0.0, part))

    def total(answers: Answers) -> float:
        result = 0.0
        for code in asked:
            own = effect(code, answers)
            q = questions[code]
            problem = code in answers and (answers[code] in q.counted) == (q.worse_when == "high")
            result += own + changed[code] * (good_effect(q) - own) if problem and changed.get(code) else own
        return result

    return 100 * sum(probability(total(s)) for s in subs) / len(subs)


def risk(asked: list[str], subs: list[Answers], questions: dict[str, QuestionInfo]) -> dict | None:
    if len(asked) < MIN_MODEL_QUESTIONS:
        return None
    average = [(code, sum(effect(code, s) for s in subs) / len(subs)) for code in asked]
    top = sorted((item for item in average if item[1] > 0.03), key=lambda item: -item[1])[:3]
    return {
        "share": estimate(asked, subs, questions, {}),
        "drivers": list(dict.fromkeys(questions[code].topic for code, _ in top)),
    }


def profiles(asked: list[str], subs: list[Answers]) -> list[dict] | None:
    if len(asked) < MIN_MODEL_QUESTIONS:
        return None
    data = DATA["profiles"]
    counts = [0] * len(data["centers"])
    for s in subs:
        z = [(s[code] - data["mean"][i]) / data["sd"][i] if code in s else 0 for i, code in enumerate(TEMPLATE)]
        distance = [sum((v - z[i]) ** 2 for i, v in enumerate(center)) for center in data["centers"]]
        counts[distance.index(min(distance))] += 1
    return [
        {"name": name, "text": text, "share": 100 * counts[i] / len(subs), "world": data["world"][i]}
        for i, (name, text) in enumerate(PROFILES)
    ]
