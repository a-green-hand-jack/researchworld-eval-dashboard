"""Write the long-format result files in results/ from aggregate/summarize outputs.
usage: python -m src.export OUT_DIR --spec matrix|split|target_set|AGG_DIR|SUM_DIR [--spec ...]
Files: curve.csv, kstar.csv, law_pred.csv, coverage.csv (real matrices). Each spec adds rows; files are rewritten from all specs."""
import sys, os, argparse, ast
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--spec', action='append', required=True)
ap.add_argument('--prefix', default='rand'); a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
METRIC = {'mse_z': ('per_bench', 'z'), 'mse_raw': ('per_bench', 'raw'), 'agg2_z': ('aggregate', 'z'), 'agg2_raw': ('aggregate', 'raw')}
curve, kst, law, cov = [], [], [], []
for spec in a.spec:
    matrix, split, tset, agg, sm = spec.split('|')
    sel_rep = (lambda x: x.str.startswith(a.prefix) & ~x.str.startswith('cat')) if tset == 'random20' else (lambda x: x == 'cat:' + tset.split(':', 1)[1])
    def load(cols):                                                    # column subsets keep the large runs (olb2, olb1: ~17M rows) within memory
        X = pd.read_parquet(os.path.join(agg, 'errors.parquet'), columns=cols); return X[sel_rep(X.rep)]
    E = load(['group', 'model', 'rep', 'draw'])
    nm = E.groupby('group', observed=True).model.nunique().sum(); nf = E.group.nunique(); nrep = E.groupby('rep', observed=True).draw.nunique().sum(); del E
    # random-selection draw band: per (rep, draw) mean over models, 10th/90th percentile over draws (mean over reps)
    R = load(['rep', 'sel', 'arm', 'k', 'draw', 'mse_z', 'mse_raw', 'agg_z', 'agg_raw']); R = R[R.sel == 'random'].copy(); R['agg2_z'] = R.agg_z ** 2; R['agg2_raw'] = R.agg_raw ** 2
    band = {}
    for v in METRIC:
        pd_ = R.groupby(['arm', 'k', 'draw'], observed=True)[v].mean().reset_index()
        band[v] = pd_.groupby(['arm', 'k'], observed=True)[v].quantile([.1, .9]).unstack().rename(columns={.1: 'draw_lo', .9: 'draw_hi'})
    for v, (mt, un) in METRIC.items():
        c = pd.read_csv(os.path.join(sm, f'curve_{v}.csv'))
        for r in c.itertuples():
            b = band[v].loc[(r.arm, r.k)] if (r.sel == 'random' and (r.arm, r.k) in band[v].index) else None
            curve.append(dict(matrix=matrix, split=split, selection=r.sel, inference=r.arm, k=r.k, target_set=tset, metric=mt, units=un,
                              err_mean=r.mean, ci_lo=r.lo, ci_hi=r.hi, rmse=np.sqrt(r.mean) if un == 'raw' and mt == 'per_bench' else np.nan,
                              draw_lo=b.draw_lo if b is not None else np.nan, draw_hi=b.draw_hi if b is not None else np.nan,
                              n_models=nm, n_families=nf, n_replicates=nrep))
    k = pd.read_csv(os.path.join(sm, 'kstar.csv'))
    for r in k.itertuples():
        kst.append(dict(matrix=matrix, split=split, target_set=tset, metric=METRIC[r.metric][0], units='z', floor_type=r.floor_type, selection=r.sel, inference=r.arm, eps=r.eps,
                        kstar_pred=r.k_pred, kstar_real=r.k_real, kstar_real_lo=r.k_lo, kstar_real_hi=r.k_hi, frac_not_reached=r.frac_not_reached,
                        floor=r.floor, err_at_kmax=r.E_at_kmax, status='ok' if np.isfinite(r.k_real) else 'not_reached'))
    # law: exact (mean over folds/reps) and closed form from the fitted spectrum
    L = pd.read_parquet(os.path.join(agg, 'law.parquet')); L = L[sel_rep(L.rep)]
    Fo = pd.read_parquet(os.path.join(agg, 'folds.parquet'))
    ks = sorted(L.k.unique()); lp = L.groupby('k')[['rand', 'greedy', 'randagg', 'greedyagg']].mean()
    psi = Fo.psi_mean.mean(); F = L.F.mean(); Fagg = L.Fagg.mean()
    gm = np.nanmean(np.array([np.pad(np.array(g), (0, max(len(x) for x in Fo.g) - len(g))) for g in Fo.g]), 0)
    for kk in ks:
        d = float((kk * gm / (psi + kk * gm)).sum())
        for mt, f, ex_r, ex_g in [('per_bench', F, lp.loc[kk, 'rand'], lp.loc[kk, 'greedy']), ('aggregate', Fagg, lp.loc[kk, 'randagg'], lp.loc[kk, 'greedyagg'])]:
            law.append(dict(matrix=matrix, split=split, target_set=tset, metric=mt, k=kk, F=f, d_k=d, E_pred_exact_random=f + ex_r, E_pred_exact_greedyA=f + ex_g,
                            E_pred_closed=f + psi * d / kk if mt == 'per_bench' else np.nan))
    # coverage: family-clustered bootstrap (B=300) of the model-weighted mean over (rep, draw) rows; coverage is stored for the ppca arm only
    rng = np.random.default_rng(0)
    del R
    E = load(['rep', 'group', 'model', 'sel', 'arm', 'k', 'cover90', 'width90']); E = E[E.arm == 'ppca']
    C = E.groupby(['sel', 'k', 'group', 'model'], observed=True)[['cover90', 'width90']].mean().reset_index()
    for (sl, kk), g in C.groupby(['sel', 'k'], observed=True):
        fam = g.groupby('group')[['cover90', 'width90']].agg(['sum', 'count']); fs, fc = fam['cover90']['sum'].values, fam['cover90']['count'].values
        bs = [fs[ix].sum() / fc[ix].sum() for ix in (rng.integers(0, len(fs), len(fs)) for _ in range(300))]
        cov.append(dict(matrix=matrix, split=split, target_set=tset, selection=sl, k=kk, nominal=0.9, empirical_coverage=g.cover90.mean(),
                        ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5), mean_width=g.width90.mean(), n_models=nm, n_families=nf))
pd.DataFrame(curve).to_csv(os.path.join(a.out, 'curve.csv'), index=False)
pd.DataFrame(kst).to_csv(os.path.join(a.out, 'kstar.csv'), index=False)
pd.DataFrame(law).to_csv(os.path.join(a.out, 'law_pred.csv'), index=False)
pd.DataFrame(cov).to_csv(os.path.join(a.out, 'coverage.csv'), index=False)
print({n: len(x) for n, x in [('curve', curve), ('kstar', kst), ('law', law), ('coverage', cov)]})
