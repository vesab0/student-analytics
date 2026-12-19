import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

REPLAY = '38300170'
LEVEL_2 = 420.07
PV = [f'PV{i}MATH' for i in range(1, 11)]
TEMPLATE = ('ST062Q01TA ST062Q02TA ST062Q03TA ST034Q03TA ST034Q06TA ST265Q03JA ST097Q06DA ST296Q04JA '
            'ST438Q03DA ST438Q04DA ST322Q01JA ST307Q01JA').split()
BANK = ('ST062Q01TA ST062Q02TA ST062Q03TA ST034Q01TA ST034Q02TA ST034Q03TA ST034Q06TA ST038Q04NA ST038Q05NA '
        'ST038Q07NA ST038Q08NA ST265Q03JA ST265Q04JA ST097Q02TA ST097Q06DA ST100Q01TA ST296Q04JA ST438Q01DA '
        'ST438Q03DA ST438Q04DA ST322Q01JA ST322Q07JA ST300Q01JA ST307Q01JA').split()

df, meta = pyreadstat.read_sav(sys.argv[1], usecols=['CNT', 'CNTSCHID', 'SENWT', *PV, *BANK])
is_replay = df.CNTSCHID == REPLAY
assert is_replay.sum() == 27
rest, replay = df[~is_replay], df[is_replay]
kosovo = rest[rest.CNT == 'KSV']


def shares(group, q, codes):
    g = group[group[q].notna()]
    return [round(100 * g.SENWT[g[q] == c].sum() / g.SENWT.sum(), 2) for c in codes]


def maths(group):
    g = group[group.PV1MATH.notna()]
    below = np.mean([np.average(g[p] < LEVEL_2, weights=g.SENWT) for p in PV])
    return {'mean': round(float(np.mean([np.average(g[p], weights=g.SENWT) for p in PV])), 1), 'below': round(100 * float(below), 1)}


questions = []
for q in BANK:
    labels = meta.variable_value_labels[q]
    codes = sorted(c for c in labels if (rest[q] == c).any())
    questions.append({
        'code': q, 'options': [labels[c] for c in codes], 'codes': [int(c) for c in codes],
        'world': shares(rest, q, codes), 'kosovo': shares(kosovo, q, codes), 'answered': int(rest[q].notna().sum()),
    })
by_code = {q['code']: q for q in questions}

def one_hot(group):
    cols = []
    for q in TEMPLATE:
        v = group[q].to_numpy()
        cols.append(np.isnan(v))
        cols += [v == c for c in by_code[q]['codes']]
    return np.column_stack(cols).astype('float32')


def enough(g):
    return g[(g[TEMPLATE].notna().sum(axis=1) >= len(TEMPLATE) / 2) & g.PV1MATH.notna()]


asked = rest.groupby('CNT')[TEMPLATE].count().min(axis=1)
train = enough(rest[(rest.CNT != 'KSV') & rest.CNT.isin(asked[asked > 0].index)])
ks = enough(kosovo)
X, Xk = one_hot(train), one_hot(ks)
fitted = [LogisticRegression(solver='newton-cholesky').fit(X, train[p] < LEVEL_2, sample_weight=train.SENWT) for p in PV[:5]]
coef = np.mean([m.coef_[0] for m in fitted], axis=0)
score, score_k = X @ coef, Xk @ coef


def platt(s, ys):
    ms = [LogisticRegression().fit(s.reshape(-1, 1), y) for y in ys]
    return np.mean([m.coef_[0, 0] for m in ms]), np.mean([m.intercept_[0] for m in ms])


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


ys = [(ks[p] < LEVEL_2).to_numpy() for p in PV[:5]]
pred = np.zeros(len(ks))
for tr, te in GroupKFold(5).split(Xk, groups=ks.CNTSCHID):
    a, b = platt(score_k[tr], [y[tr] for y in ys])
    pred[te] = sigmoid(a * score_k[te] + b)
actual = np.mean(ys, axis=0)
by_school = pd.DataFrame({'s': ks.CNTSCHID.to_numpy(), 'y': actual, 'p': pred}).groupby('s').agg(y=('y', 'mean'), p=('p', 'mean'), n=('y', 'size'))
by_school = by_school[by_school.n >= 15]
a, b = platt(score_k, ys)
print(f'model: {len(train)} students, Kosovo actual {actual.mean():.3f} predicted {pred.mean():.3f}, '
      f'AUC {np.mean([roc_auc_score(y, pred) for y in ys]):.3f}, school error {(by_school.y - by_school.p).abs().mean():.3f}, '
      f'replay {sigmoid(a * (one_hot(replay) @ coef) + b).mean():.3f}')

weights, i = {}, 0
for q in TEMPLATE:
    n = len(by_code[q]['codes']) + 1
    w = coef[i:i + n]
    mean = float(np.average(X[:, i:i + n] @ w, weights=train.SENWT))
    weights[q] = {'blank': round(float(w[0] - mean), 4), 'options': [round(float(x - mean), 4) for x in w[1:]]}
    b += a * mean
    i += n

V = train[TEMPLATE].astype(float)
mean, sd = V.mean(), V.std()
Z = ((V - mean) / sd).fillna(0).to_numpy()
km = KMeans(4, random_state=0, n_init=5).fit(Z[np.random.default_rng(0).choice(len(Z), 80_000, replace=False)])


def mix(group):
    z = ((group[TEMPLATE] - mean) / sd).fillna(0).to_numpy()
    return (100 * pd.Series(group.SENWT.to_numpy()).groupby(km.predict(z)).sum() / group.SENWT.sum()).round(1).reindex(range(4), fill_value=0).tolist()


low = [round(100 * float(np.average(train.PV1MATH[km.predict(Z) == k] < LEVEL_2, weights=train.SENWT[km.predict(Z) == k]))) for k in range(4)]
print(pd.DataFrame(km.cluster_centers_.round(2).T, index=TEMPLATE).to_string(), '\nworld', mix(train), 'kosovo', mix(ks), 'below level 2', low)

rows = replay.sample(frac=1, random_state=1)[BANK]
out = {
    'students': len(df), 'countries': int(df.CNT.nunique()), 'kosovoStudents': int((df.CNT == 'KSV').sum()),
    'maths': {'world': maths(df), 'kosovo': maths(df[df.CNT == 'KSV']), 'replay': round(100 * float(np.mean([(replay[p] < LEVEL_2).mean() for p in PV])))},
    'template': TEMPLATE, 'questions': questions,
    'model': {'slope': round(float(a), 4), 'intercept': round(float(b), 4), 'weights': weights},
    'profiles': {'mean': mean.round(4).tolist(), 'sd': sd.round(4).tolist(), 'centers': km.cluster_centers_.round(3).tolist(), 'world': mix(train)},
    'replay': [[None if pd.isna(x) else int(x) for x in r] for r in rows.to_numpy()],
    'quality': {'noMaths': int(df.PV1MATH.isna().sum()), 'noSchool': int(df.CNTSCHID.isna().sum()),
                'noAnswers': int((df[BANK].notna().sum(axis=1) == 0).sum()), 'blank': int(df[BANK].isna().sum().sum()), 'answers': int(df[BANK].notna().sum().sum())},
}
path = Path(__file__).parent.parent / 'src/demo/data/pisa.json'
path.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
print(path, path.stat().st_size, out['maths'], out['quality'])
for q in questions:
    print(q['code'], list(zip(q['codes'], q['options'])))
