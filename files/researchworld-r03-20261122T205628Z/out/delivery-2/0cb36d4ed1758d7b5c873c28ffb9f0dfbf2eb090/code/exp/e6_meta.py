"""E6 meta: replays the split structure of e6_shift.py (same rng draws) and records, per split, the fit size M and the selected rank r.
usage: python exp/e6_meta.py SETTING OUT [--rep R] [--max_models N]
E6: shift (random / temporal / leave-family-out) and stopping rules (model-based vs split-conformal).
usage: python exp/e6_shift.py SETTING OUT [--rep R]
Per split: history is divided into proper-train (75%) and calibration (25%) models; the predictor is fitted on
proper-train only; calibration residuals give the conformal quantile; test models are the shifted block.
Rows: (split, fold, selector/method, k): predicted RMSE (model-based), conformal quantiles, test statistics."""
import sys, os, argparse, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from settings import mteb_setting, llm_setting
from infer import Ctx, GaussPred
import fa as FA, bselect as SEL
from mteb_matrix import load_long

ap = argparse.ArgumentParser()
ap.add_argument('setting'); ap.add_argument('out'); ap.add_argument('--rep', type=int, default=0)
ap.add_argument('--kgrid', default='1,2,3,4,5,6,8,10,12,15,20,30,40'); ap.add_argument('--alpha', type=float, default=0.1)
ap.add_argument('--max_models', type=int, default=0)
a = ap.parse_args()
LLM = a.setting in ('OLMB40', 'HELMMMLU', 'HELMLITE', 'OLMB6', 'LIVEBENCH')
s = llm_setting(a.setting) if LLM else mteb_setting(a.setting)
if LLM and a.max_models and len(s['X']) > a.max_models:
    M0 = len(s['X'])
    sub = np.sort(np.random.default_rng([a.rep, 5]).choice(len(s['X']), a.max_models, replace=False))
    s = {k: (v[sub] if isinstance(v, np.ndarray) and v.ndim >= 1 and len(v) == len(s['X']) else v) for k, v in s.items()}
    s['models'] = [s['models'][i] for i in sub]
    for k_ in ('groups', 'date'):                # the filter above skips Arrow arrays: subset those still at full length
        if len(s[k_]) == M0: s[k_] = np.asarray(s[k_])[sub]
X, obs = s['X'], s['obs']; M, N = X.shape
if LLM:
    date = s['date']; fam = np.asarray(s['groups'])
else:
    meta = pd.read_parquet('data/mteb_models.parquet'); prim = load_long()[['model', 'revision']].drop_duplicates()
    meta = prim.merge(meta, on=['model', 'revision'], how='left').set_index('model').loc[s['models']]
    date = pd.to_datetime(meta.release_date, errors='coerce').values.astype('datetime64[D]').astype(float)
    fam = np.array([m.split('__')[0] for m in s['models']])
rng = np.random.default_rng([a.rep, 77])
kgrid = [int(x) for x in a.kgrid.split(',')]
dense = obs.all()


def splits():
    perm = rng.permutation(M)
    for i, te in enumerate(np.array_split(perm, 5)):
        yield 'random', i, te
    ok = np.where(~np.isnan(date))[0]; o = ok[np.argsort(date[ok], kind='stable')]
    blocks = np.array_split(o, 5)
    for i in range(1, 5):                        # forward chaining: test block i, history = earlier blocks only
        yield 'temporal', i, blocks[i], np.concatenate(blocks[:i])
    fams = rng.permutation(np.unique(fam)); fold_of = {f: i % 5 for i, f in enumerate(fams)}
    fo = np.array([fold_of[f] for f in fam])
    for i in range(5):
        yield 'family', i, np.where(fo == i)[0]


rows = []
for sp in splits():
    typ, fi, te = sp[:3]
    hist = sp[3] if len(sp) > 3 else np.setdiff1d(np.arange(M), te)
    if typ == 'family':
        hist = np.setdiff1d(np.arange(M), te)
    if len(te) < 5 or len(hist) < 25:
        continue
    h = rng.permutation(hist); ncal = max(len(h) // 4, 8); cal, pt = h[:ncal], h[ncal:]
    keep = np.where(obs[pt].sum(0) >= 15)[0]
    ctx = Ctx(X[np.ix_(pt, keep)], obs[np.ix_(pt, keep)], rank_nfold=3, seed=fi,
              ranks=tuple(r for r in ((0, 1, 2, 3, 4, 6, 8, 12) if dense else (0, 1, 2, 3, 4, 6)) if r <= max(1, len(keep) // 2)))
    rows.append(dict(setting=a.setting, rep=a.rep, split=typ, fold=fi, M_fit=len(pt), M_eff=float(np.median(obs[np.ix_(pt, keep)].sum(0))), r=int(ctx.r), n_keep=len(keep)))
    print(typ, fi, 'M', len(pt), 'r=', ctx.r, flush=True)
os.makedirs(a.out, exist_ok=True)
pd.DataFrame(rows).to_csv(f"{a.out}/e6meta_{a.setting}_rep{a.rep}.csv", index=False)
