"""H8 (idea-repo method_and_theory.md section 6.1, M3): shift-aware fit under a rolling-origin temporal split.

python scripts/43_r5_temporal.py --data mteb_A|mteb_B|oll --out FILE.parquet [--cuts 0.40:0.85:0.05 --test_frac 0.15]

Rolling origin: history = the earliest c models by release date, test = the next 15% (windows overlap, a model is tested in up to three
cuts; the exporter averages over cuts per model and resamples models).  Models without a date are dropped.
Variants, both fitted on history rows only and with the same rank (held-out likelihood on the history, unweighted):
  unw : factor analysis, equal row weights, selection greedy A on the fitted model;
  sa  : the same with exponential row weights w_i = 2^(-(t_ref - t_i)/h); h = f * (history date span), f in {inf, 1, 0.5, 0.25} chosen by
        rolling-origin CV inside the history (3 inner cuts at 0.5/0.65/0.8 of the history, inner test = next 20% of the history, criterion
        = mean over k in {2,5,12} of the squared error on the targets; ties go to inf, i.e. a shift-aware fit that is no weighting).
Calibration (conformal): the most recent 30% of the history is held out as calibration models; the factor model is refitted on the older 70%
(same weights rule, same h), run as a pseudo-new model on each calibration model (selection and inference as for a test model), and the 90%
quantile q90 of the absolute residuals on the targets is the interval half-width.  Both variants use this temporal block (so the comparison
isolates the weighting); the Gaussian posterior interval is reported as well (cov_gauss).
Targets: dense matrices (MTEB A, OLL v1) a fixed 25% of the benchmarks per cut (rng seeded by the cut id), never selectable; MTEB B (sparse)
per model a random 25% of its observed tasks, candidates the rest, as in the delivered runs (rng seeded by cut id and model).
Rows: one per (cut, test model, k, variant).
"""
import os, sys, argparse, time, zlib, json
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import data as dd, methods as mt, sparse as sp, r5
from fa import FA

ap = argparse.ArgumentParser()
ap.add_argument('--data', default='mteb_A'); ap.add_argument('--out', required=True)
ap.add_argument('--cuts', default='0.40:0.85:0.05'); ap.add_argument('--test_frac', type=float, default=0.15)
ap.add_argument('--max_models', type=int, default=0)
ap.add_argument('--max_inner_test', type=int, default=60)
args = ap.parse_args()
lo, hi, st = map(float, args.cuts.split(':'))
CUTS = [round(c, 4) for c in np.arange(lo, hi - 1e-9, st)]
KS = [2, 5, 12]
FRACS = [np.inf, 1.0, 0.5, 0.25]
MIN_OBS, MIN_HIST = 40, 15

D = dd.load_mteb('B') if args.data == 'mteb_B' else (dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll())
SPARSE = args.data == 'mteb_B'
if args.max_models and len(D['models']) > args.max_models:
    keep = np.sort(np.random.default_rng(7).choice(len(D['models']), args.max_models, replace=False))
    for k in ('X', 'date', 'org', 'models'):
        D[k] = np.asarray(D[k])[keep] if k != 'models' else [D['models'][i] for i in keep]
X = D['X']; N = X.shape[1]
dt = pd.to_datetime(D['date'])
ok = np.where(~pd.isna(dt))[0]
order = ok[np.argsort(dt[ok].values, kind='stable')]
days = (dt[order] - dt[order][0]).days.values.astype(float)          # days since the first model, in date order
nM = len(order)
print(args.data, 'models with a date', nM, 'cuts', CUTS, flush=True)


def weights(t, h_abs):
    if not np.isfinite(h_abs): return None
    return 2.0 ** (-(t.max() - t) / h_abs)


def targets_for(xrow, key, col_ok, T0=None):
    """(T, cand) for a model: fixed T0 on dense matrices; random 25% of the observed tasks on B."""
    if not SPARSE:
        return T0, np.setdiff1d(np.arange(N), T0)
    obs = ~np.isnan(xrow); O = np.where(obs & col_ok)[0]
    if len(O) < MIN_OBS: return None, None
    T = np.sort(np.random.default_rng(zlib.crc32(key.encode())).choice(O, int(round(0.25 * len(O))), replace=False))
    return T, np.setdiff1d(O, T)


def run_rows(fa, Xrows, keys, col_ok, T0, ks=KS):
    """Per (row, k): squared error mean over T, Gaussian 90% coverage, absolute residuals on the targets.  Rows without targets are skipped."""
    out = {k: [] for k in ks}
    for i in range(len(Xrows)):
        T, cand = targets_for(Xrows[i], keys[i], col_ok, T0)
        if T is None: continue
        ks_i = [k for k in ks if k <= len(cand) // 2]
        if not ks_i: continue
        ordr = r5.greedy_A_multi(fa.Lam, fa.psi, max(ks_i), cand)
        for k in ks_i:
            S = ordr[:k]
            m, v = fa.predict(Xrows[i][S], S, T)
            res = m - Xrows[i][T]
            out[k].append(dict(i=i, mse=float((res ** 2).mean()), cov_gauss=float((np.abs(res) <= 1.6449 * np.sqrt(v)).mean()), ares=np.abs(res)))
    return out


def inner_cv(Xh, th, col_ok, r, T0, sid):
    """Mean squared error over inner cuts, per half-life fraction."""
    n = len(th); span = th.max() - th.min()
    err = {f: [] for f in FRACS}
    for q in (0.5, 0.65, 0.8):
        a = int(q * n); b = min(n, a + int(0.2 * n))
        if b - a < 3 or a < 15: continue
        tr, te = np.arange(a), np.arange(a, b)
        if len(te) > args.max_inner_test:
            te = np.sort(np.random.default_rng(zlib.crc32(f'{sid}-in{q}'.encode())).choice(te, args.max_inner_test, replace=False))
        for f in FRACS:
            fa = FA(r, iters=100 if SPARSE else 200).fit(Xh[tr], weights(th[tr], f * span))
            o = run_rows(fa, Xh[te], [f'{sid}-in{q}-{j}' for j in te], col_ok, T0)
            err[f].append(np.mean([np.mean([d['mse'] for d in o[k]]) for k in KS if o[k]]))
    return {f: float(np.mean(v)) if v else np.inf for f, v in err.items()}


def one_cut(c):
    sid = f'temporal_c{int(round(c * 100))}'
    t0 = time.time()
    a = int(c * nM); b = min(nM, a + int(args.test_frac * nM))
    itr, ite = order[:a], order[a:b]
    th = days[:a]; span = th.max() - th.min()
    rng = np.random.default_rng(zlib.crc32(sid.encode()))
    Xh_raw, Xt_raw = X[itr], X[ite]
    mu, sd = np.nanmean(Xh_raw, 0), np.nanstd(Xh_raw, 0) + 1e-9
    Xh, Xt = (Xh_raw - mu) / sd, (Xt_raw - mu) / sd
    col_ok = (~np.isnan(Xh_raw)).sum(0) >= (MIN_HIST if SPARSE else 1)
    T0 = None
    if not SPARSE:
        T0 = np.sort(rng.choice(N, int(round(0.25 * N)), replace=False))
    if SPARSE:
        r, _ = sp.choose_rank_sparse(Xh, sp.RANKS_B, seed=int(rng.integers(1 << 30)))
    else:
        r, _ = mt.choose_rank_fa(Xh, [q for q in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16) if q < min(Xh.shape) // 2], seed=int(rng.integers(1 << 30)))
    # ---- half-life by rolling-origin CV inside the history
    cv = inner_cv(Xh, th, col_ok, r, T0, sid)
    best = min(FRACS, key=lambda f: (cv[f], -f if np.isfinite(f) else -1e9))     # lowest error; ties -> the largest f (inf first)
    h_abs = best * span
    iters = 150 if SPARSE else 300
    fits = {'unw': FA(r, iters=iters).fit(Xh), 'sa': FA(r, iters=iters).fit(Xh, weights(th, h_abs))}
    # ---- temporal-block conformal calibration: older 70% fit, most recent 30% as calibration models
    nc = int(0.3 * a); old, cal = np.arange(a - nc), np.arange(a - nc, a)
    cfit = {'unw': FA(r, iters=iters).fit(Xh[old]), 'sa': FA(r, iters=iters).fit(Xh[old], weights(th[old], h_abs))}
    q90 = {}
    for v in ('unw', 'sa'):
        o = run_rows(cfit[v], Xh[cal], [f'{sid}-cal{j}' for j in cal], col_ok, T0)
        q90[v] = {k: r5.conf_q(np.concatenate([d['ares'] for d in o[k]]), 0.9) for k in KS if o[k]}
    # ---- test
    rows = []
    for v in ('unw', 'sa'):
        o = run_rows(fits[v], Xt, [f'{sid}-t{j}' for j in ite], col_ok, T0)
        for k in KS:
            for d in o[k]:
                T, cand = targets_for(Xt[d['i']], f'{sid}-t{ite[d["i"]]}', col_ok, T0)
                rows.append(dict(cut=c, split=sid, model=int(ite[d['i']]), variant=v, k=k, mse_std=d['mse'], cov_gauss=d['cov_gauss'],
                                 cov_conf=float((d['ares'] <= q90[v][k]).mean()), q90=q90[v][k], hl_frac=best, rank=r, M_hist=a))
    # reference rows (k = 0, history mean) for the scale
    for j in range(len(ite)):
        T, cand = targets_for(Xt[j], f'{sid}-t{ite[j]}', col_ok, T0)
        if T is None: continue
        rows.append(dict(cut=c, split=sid, model=int(ite[j]), variant='mean', k=0, mse_std=float((Xt[j][T] ** 2).mean()), M_hist=a))
    print(sid, 'h_frac', best, {str(f): round(e, 4) for f, e in cv.items()}, 'rank', r, round(time.time() - t0), 's', flush=True)
    return rows


if __name__ == '__main__':
    out = []
    for c in CUTS:
        out += one_cut(c)
        pd.DataFrame(out).to_parquet(args.out)
