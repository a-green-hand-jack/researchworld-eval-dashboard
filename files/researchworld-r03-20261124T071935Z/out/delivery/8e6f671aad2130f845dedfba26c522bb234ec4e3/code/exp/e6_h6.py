"""H6 inside the k* rule on the family-held-out folds of E6 (post-hoc, request idea-review #8, item 1).
usage: python3 -I exp/e6_h6.py SETTING OUT [--rep R]   -> OUT/e6h6_<SETTING>_rep<R>.parquet
Reproduces the 'family' splits of exp/e6_shift.py exactly (same rng stream, same proper-train/calibration partition, same fit; the script
asserts pred_rmse and d3_rmse against results/E6d3 when present) and adds, for the greedyA + FA predictor only, the H6 shift multiplier:
the history of a split (all models outside the test families) is cut into <= 10 inner leave-family-out folds (family = organisation prefix
of the model id); each inner fold is fitted with the rank of the split's fit (no rank selection), the A_all greedy order of the inner fit,
M = the inner training size; per inner fold j and k the measured error of the inner test models is compared with the d3 forecast of the same
inner fit.  Rows: (split fold, inner fold j, k) with rho_rms = sqrt(mean mse)/d3 forecast (RMS scale, as exp/h6_shift.py) and
rho_mean = mean per-model RMSE / d3 forecast (the statistic that the E6 'truth' k* uses).  Rho-hat and the rules are formed in exp/analyze_e6h6.py."""
import sys, os, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from settings import mteb_setting, llm_setting
from infer import Ctx
import fa as FA, bselect as SEL
D3A, D3B, D3E = 5.3, 3.2, -1.7
ap = argparse.ArgumentParser(); ap.add_argument('setting'); ap.add_argument('out'); ap.add_argument('--rep', type=int, default=0)
ap.add_argument('--kgrid', default='1,2,3,4,5,6,8,10,12,15,20,30,40'); ap.add_argument('--max_inner', type=int, default=10); ap.add_argument('--max_models', type=int, default=0)
a = ap.parse_args()
LLM = a.setting in ('OLMB40', 'HELMMMLU', 'HELMLITE', 'OLMB6', 'LIVEBENCH')
s = llm_setting(a.setting) if LLM else mteb_setting(a.setting)
if LLM and a.max_models and len(s['X']) > a.max_models:       # the subsample of exp/e6_shift.py, same rng
    M0 = len(s['X'])
    sub = np.sort(np.random.default_rng([a.rep, 5]).choice(len(s['X']), a.max_models, replace=False))
    s = {k: (v[sub] if isinstance(v, np.ndarray) and v.ndim >= 1 and len(v) == len(s['X']) else v) for k, v in s.items()}
    s['models'] = [s['models'][i] for i in sub]
    for k_ in ('groups', 'date'):
        if len(s[k_]) == M0: s[k_] = np.asarray(s[k_])[sub]
X, obs = s['X'], s['obs']; M, N = X.shape
fam = np.asarray(s['groups']) if LLM else np.array([m.split('__')[0] for m in s['models']]); dense = obs.all()
rng = np.random.default_rng([a.rep, 77]); kgrid = [int(x) for x in a.kgrid.split(',')]
ref = f"results/E6d3/{a.setting}/e6_{a.setting}_rep{a.rep}.parquet"
ref = pd.read_parquet(ref) if os.path.exists(ref) else None


def d3_factor(par, Mfit, S):
    r = par['Lam'].shape[1]
    qk = float(r - np.trace(FA.gain_matrix(par['Lam'], par['psi'], S)[1])) if r and len(S) else 0.0
    return np.exp((D3A + D3B * qk) / (Mfit - D3E))


def evaluate(par, Xs, Os, order, k, Mfit):
    rm, v2, d2 = [], [], []
    S0 = order[:k]
    for i in range(len(Xs)):
        S = S0[Os[i, S0]]; T = np.setdiff1d(np.where(Os[i])[0], S)
        if len(T) < 3: continue
        yh = FA.predict_fa(par, S, Xs[i, S][None, :])[0]; v = FA.predicted_mse(par, S, np.arange(Xs.shape[1])); f = d3_factor(par, Mfit, S)
        e = yh[T] - Xs[i, T]; rm.append(np.sqrt((e ** 2).mean())); v2.append(v[T]); d2.append(v[T] * f)
    return np.array(rm), v2, d2


# the rng stream of exp/e6_shift.py: 5 random splits, 4 temporal (no rng), 5 family splits; 'h' permutation per split that passes the size filter
perm = rng.permutation(M)
sp = [('random', i, te) for i, te in enumerate(np.array_split(perm, 5))]
import pandas as _pd
if LLM: date = s['date']
else:
    from mteb_matrix import load_long
    meta = _pd.read_parquet('data/mteb_models.parquet'); prim = load_long()[['model', 'revision']].drop_duplicates()
    meta = prim.merge(meta, on=['model', 'revision'], how='left').set_index('model').loc[s['models']]
    date = _pd.to_datetime(meta.release_date, errors='coerce').values.astype('datetime64[D]').astype(float)
ok = np.where(~np.isnan(date))[0]; o = ok[np.argsort(date[ok], kind='stable')]; blocks = np.array_split(o, 5)
for i in range(1, 5): sp.append(('temporal', i, blocks[i], np.concatenate(blocks[:i])))
rows = []


def splits_all():
    for t in sp: yield t
    fams = rng.permutation(np.unique(fam)); fold_of = {f: i % 5 for i, f in enumerate(fams)}; fo = np.array([fold_of[f] for f in fam])   # drawn lazily, as in e6_shift.py
    for i in range(5): yield ('family', i, np.where(fo == i)[0])


for t in splits_all():
    typ, fi, te = t[:3]
    hist = t[3] if len(t) > 3 else np.setdiff1d(np.arange(M), te)
    if typ == 'family': hist = np.setdiff1d(np.arange(M), te)
    if len(te) < 5 or len(hist) < 25: continue
    h = rng.permutation(hist); ncal = max(len(h) // 4, 8); cal, pt = h[:ncal], h[ncal:]
    if typ != 'family': continue                      # (the h permutation above keeps the rng stream of e6_shift.py)
    keep = np.where(obs[pt].sum(0) >= 15)[0]
    ctx = Ctx(X[np.ix_(pt, keep)], obs[np.ix_(pt, keep)], rank_nfold=3, seed=fi,
              ranks=tuple(r for r in ((0, 1, 2, 3, 4, 6, 8, 12) if dense else (0, 1, 2, 3, 4, 6)) if r <= max(1, len(keep) // 2)))
    r = ctx.r; Mfit = len(pt); cands = np.arange(len(keep)); order = SEL.greedy_design(ctx.par, cands, max(kgrid), 'A_all')
    if ref is not None:                                # reproduction check of the E6d3 rows of this split
        for k in (kgrid[0], 5, 12):
            if k not in kgrid: continue
            Xt = (X[np.ix_(cal, keep)] - ctx.m) / ctx.sd; Ot = obs[np.ix_(cal, keep)]       # pred_rmse / d3_rmse / cal_rmse_mean of E6 are on the calibration models
            rm, v2, d2 = evaluate(ctx.par, Xt, Ot, order, k, Mfit)
            g = ref[(ref.split == 'family') & (ref.fold == fi) & (ref.selector == 'greedyA') & (ref.method == 'fa') & (ref.k == k)]
            if len(g) == 0 or len(rm) == 0: continue                 # E6 skipped this (fold, k): no calibration model with >= 3 targets
            g = g.iloc[0]
            p, d = np.sqrt(np.mean(np.concatenate(v2))), np.sqrt(np.mean(np.concatenate(d2)))
            assert abs(p - g.pred_rmse) < 1e-6 and abs(d - g.d3_rmse) < 1e-6 and abs(rm.mean() - g.cal_rmse_mean) < 1e-6, (fi, k, p, g.pred_rmse, d, g.d3_rmse)
    rr = np.random.default_rng([a.rep, fi, 606])
    uf = rr.permutation(np.unique(fam[hist])); K = min(a.max_inner, len(uf))
    fio = {f: i % K for i, f in enumerate(uf)}; fi_in = np.array([fio[f] for f in fam[hist]])
    for j in range(K):
        te_in, tr_in = hist[fi_in == j], hist[fi_in != j]
        c2 = Ctx(X[np.ix_(tr_in, keep)], obs[np.ix_(tr_in, keep)], r=r, seed=a.rep * 100 + fi)
        Xi = (X[np.ix_(te_in, keep)] - c2.m) / c2.sd; Oi = obs[np.ix_(te_in, keep)]
        ord2 = SEL.greedy_design(c2.par, cands, max(kgrid), 'A_all')
        for k in kgrid:
            rm, v2, d2 = evaluate(c2.par, Xi, Oi, ord2, k, len(tr_in))
            if len(rm) == 0: continue
            d3 = np.sqrt(np.mean(np.concatenate(d2))); nv = np.sqrt(np.mean(np.concatenate(v2)))
            rows.append(dict(setting=a.setting, rep=a.rep, fold=fi, r=r, inner=j, k=k, n_models=len(rm), M_in=len(tr_in), measured_rms=float(np.sqrt((rm ** 2).mean())),
                             measured_mean=float(rm.mean()), naive=float(nv), d3=float(d3), rho_rms=float(np.sqrt((rm ** 2).mean()) / d3), rho_mean=float(rm.mean() / d3)))
    print(a.setting, a.rep, 'family fold', fi, 'r=', r, 'inner', K, flush=True)
os.makedirs(a.out, exist_ok=True)
pd.DataFrame(rows).to_parquet(f"{a.out}/e6h6_{a.setting}_rep{a.rep}.parquet"); print('done')
