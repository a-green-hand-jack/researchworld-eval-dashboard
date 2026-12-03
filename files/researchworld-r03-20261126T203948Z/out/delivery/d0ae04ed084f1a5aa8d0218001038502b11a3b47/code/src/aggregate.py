"""Merge fold pickles into tidy tables. usage: python -m src.aggregate RUN_DIR OUT_DIR
errors.parquet: one row per (fold group, test model, T-rep, selector, draw, k, arm) with z- and raw-unit errors,
aggregate (mean over T) errors, and for the FA arm interval coverage/width at 90%.
folds.parquet: per fold hyper-parameters, spectrum g, noise; law.parquet: per (fold, rep, k) predicted error.
tau.parquet: mean per-target Kendall tau across test models (pooled over folds) per (rep, selector, draw, k, arm)."""
import sys, os, glob, pickle, re
import numpy as np, pandas as pd
from scipy.stats import kendalltau
from . import infer, data

run, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
TAU_K = (1, 2, 3, 5, 8, 12, 20, 32)
rows, folds, laws = [], [], []
tau_in = {}
for fn in sorted(glob.glob(os.path.join(run, 'fold_*.pkl'))):
    f = pickle.load(open(fn, 'rb'))
    sd = f['sd']; nt = len(f['test_models'])
    Wg = (f['W'] ** 2).mean(0)
    folds.append(dict(group=f['group'], n_test=nt, n_hist=f['n_hist'], r_design=f['r_design'], lam_design=f['lam_design'],
                      psi_mean=float(f['psi'].mean()), g=Wg.tolist(), rank_k=str(f['rank_k']), tune_time=f['tune_time']))
    for rep in f['reps']:
        T = rep['T']; truth = f['truth'][:, T]; sdT = sd[T]
        sets = rep['sets']; pred = rep['pred']
        err = pred - truth[None, None]                       # sets x arms x test x T
        mse = (err ** 2).mean(-1)
        mse_raw = ((err * sdT) ** 2).mean(-1)
        agg = err.mean(-1)                                   # error of the predicted mean over T (z units, unweighted)
        agg_raw = (err * sdT).mean(-1)
        z = 1.645 * rep['psd'][:, None, :]                   # sets x 1 x T
        ai = infer.ARMS.index('ppca')
        cover = (np.abs(err[:, ai]) <= z[:, 0, None, :]).mean(-1)   # sets x test
        width = (2 * z[:, 0]).mean(-1)                       # sets
        nS, nA = err.shape[0], len(infer.ARMS)
        gname = (f.get('test_family') or [data.mteb_family(m) for m in f['test_models']]) if re.fullmatch(r'T\d', str(f['group'])) else [f['group']] * nt   # temporal folds: bootstrap clusters are families
        sel_a = np.array([x[0] for x in sets], dtype=object); d_a = np.array([x[1] for x in sets]); k_a = np.array([x[2] for x in sets])
        ar_a = np.array(infer.ARMS, dtype=object)
        # row order as before: set (outer), test model, arm (inner)
        cov = np.full((nS, nt, nA), np.nan); cov[:, :, ai] = cover
        wid = np.full((nS, nt, nA), np.nan); wid[:, :, ai] = width[:, None]
        n = nS * nt * nA
        rows.append(pd.DataFrame(dict(
            group=np.array(gname, dtype=object)[np.tile(np.repeat(np.arange(nt), nA), nS)], model=np.array(f['test_models'], dtype=object)[np.tile(np.repeat(np.arange(nt), nA), nS)],
            rep=rep['name'], sel=np.repeat(sel_a, nt * nA), draw=np.repeat(d_a, nt * nA), k=np.repeat(k_a, nt * nA), arm=np.tile(ar_a, nS * nt),
            mse_z=mse.transpose(0, 2, 1).reshape(n), mse_raw=mse_raw.transpose(0, 2, 1).reshape(n),
            agg_z=agg.transpose(0, 2, 1).reshape(n), agg_raw=agg_raw.transpose(0, 2, 1).reshape(n),
            cover90=cov.reshape(n), width90=wid.reshape(n))))
        L = rep['law']
        for i, k in enumerate(L['k']):
            laws.append(dict(group=f['group'], rep=rep['name'], k=k, F=L['F'], Fagg=L['Fagg'], rand=L['rand'][i], randagg=L['randagg'][i],
                             greedy=L['greedy'][i], greedyagg=L['greedyagg'][i], nT=len(T)))
        key = rep['name']
        keep = [i for i, x in enumerate(sets) if x[2] in TAU_K]           # only these sets enter the tau table (keeps memory down on large runs)
        tau_in.setdefault(key, []).append((f['test_models'], T, truth, pred[keep], [sets[i] for i in keep]))
from pandas.api.types import union_categoricals, CategoricalDtype
for c in ('group', 'model', 'rep', 'sel', 'arm'):                          # categorical columns: same values, a fraction of the memory of 17M object cells
    cats = union_categoricals([d[c].astype('category') for d in rows]).categories
    for d in rows: d[c] = d[c].astype(CategoricalDtype(cats))
E = pd.concat(rows, ignore_index=True); del rows
E.to_parquet(os.path.join(out, 'errors.parquet'))
pd.DataFrame(folds).to_parquet(os.path.join(out, 'folds.parquet'))
pd.DataFrame(laws).to_parquet(os.path.join(out, 'law.parquet'))
# Kendall tau pooled over folds (rep with same T in every fold)
trows = []
for key, lst in tau_in.items():
    sets = lst[0][4]
    truth = np.concatenate([x[2] for x in lst], 0)
    pred = np.concatenate([x[3] for x in lst], 2)           # sets x arms x test_all x T
    if truth.shape[0] < 5: continue
    for si, (sel, d, k) in enumerate(sets):
        for a, arm in enumerate(infer.ARMS):
            if arm == 'colmean': continue
            taus = [kendalltau(pred[si, a, :, j], truth[:, j])[0] for j in range(truth.shape[1])]
            trows.append((key, sel, d, k, arm, float(np.nanmean(taus))))
pd.DataFrame(trows, columns=['rep', 'sel', 'draw', 'k', 'arm', 'tau']).to_parquet(os.path.join(out, 'tau.parquet'))
print(E.shape, len(folds), len(laws), len(trows))
