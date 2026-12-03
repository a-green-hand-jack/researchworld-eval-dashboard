"""Round-5 result exporter: run directories of scripts/40-44 -> results/r5_*.csv (every file starts with # header lines; read with comment='#').

python scripts/45_r5_export.py [--runs /hutian/r5] [--out results] [--B 1000] [--only paired,stack,stopping,...]

Uncertainty: percentile bootstrap over TEST MODELS (B = 1000, seed 12345); per-model values are first averaged over every split in which the
model was held out; the resamples are shared within a run, so every difference is a paired bootstrap difference.  Multiplicity: Holm over the 28
comparisons of the new primary family F2 (idea-repo method_and_theory.md section 6.3: H6 12, H8 9, H9 3, H10 4); H7, H1', H5' carry their own
pre-declared tests; everything else is exploratory and labelled so.
"""
import os, sys, glob, json, argparse, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from stats import holm

ap = argparse.ArgumentParser()
ap.add_argument('--runs', default='/hutian/r5'); ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'results'))
ap.add_argument('--B', type=int, default=1000); ap.add_argument('--only', default='')
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
ONLY = set(args.only.split(',')) if args.only else None
SEED, BOOT = 12345, args.B
KS_H1 = [1, 2, 3, 5, 8, 12, 20]
F2K = [2, 5, 12]
want = lambda n: ONLY is None or n in ONLY


def write(name, df, lines):
    p = os.path.join(args.out, name)
    with open(p, 'w') as f:
        f.write(''.join('# ' + l + '\n' for l in lines))
        df.to_csv(f, index=False, float_format='%.6g')
    print('wrote', name, len(df), flush=True)


META = 'produced by scripts/45_r5_export.py (git commit recorded in README.md) from the round-5 run directories, bootstrap seed %d, B=%d resamples of test models' % (SEED, BOOT)
ci = lambda b: (float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5)))


class Run:
    def __init__(self, key, dirname):
        self.key = key
        d = os.path.join(args.runs, dirname)
        fs = [f for f in sorted(glob.glob(os.path.join(d, '*.parquet'))) if not f.endswith('.cal.parquet')]
        self.ok = bool(fs)
        if not self.ok: return
        self.d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
        cf = [f for f in sorted(glob.glob(os.path.join(d, '*.cal.parquet')))]
        self.cal = pd.concat([pd.read_parquet(f) for f in cf], ignore_index=True) if cf else pd.DataFrame()
        self.infos = {os.path.basename(f)[:-10]: json.load(open(f)) for f in sorted(glob.glob(os.path.join(d, '*.info.json')))}
        self.pm = self.d.groupby(['selector', 'inference', 'k', 'model'])['mse_std'].mean().reset_index()
        self.models = np.sort(self.pm.model.unique()); self.n = len(self.models)
        self.pos = {m: i for i, m in enumerate(self.models)}
        rng = np.random.default_rng(SEED)
        self.W = np.stack([np.bincount(r, minlength=self.n) for r in rng.integers(0, self.n, (BOOT, self.n))]).astype(np.float64)
        self.n_splits = self.d.split.nunique()
        self._c = {}

    def vec(self, sel, inf, k):
        ck = (sel, inf, k)
        if ck not in self._c:
            x = self.pm[(self.pm.selector == sel) & (self.pm.inference == inf) & (self.pm.k == k)]
            v = np.full(self.n, np.nan)
            if len(x): v[[self.pos[m] for m in x.model.values]] = x.mse_std.values
            self._c[ck] = v
        return self._c[ck]

    def boot_rmse(self, v):
        m = ~np.isnan(v); v0 = np.where(m, v, 0.0)
        b = np.sqrt((self.W @ v0) / np.maximum(self.W @ m.astype(float), 1e-12))
        return b, math.sqrt(max(v0.sum() / max(m.sum(), 1), 0.0)), int(m.sum())

    def ks(self, sel, inf):
        return sorted(self.pm[(self.pm.selector == sel) & (self.pm.inference == inf)].k.unique())


RUNS = {('mteb_A', 'random'): 'A_random', ('mteb_A', 'family'): 'A_family', ('oll_v1', 'random'): 'OLL_random', ('oll_v1', 'family'): 'OLL_family',
        ('mteb_B', 'random'): 'B_random', ('mteb_B', 'family'): 'B_family'}
runs = {}
for key, dn in RUNS.items():
    r = Run(key, dn)
    if r.ok: runs[key] = r
print('runs:', {k: (v.n, v.n_splits) for k, v in runs.items()}, flush=True)


def diff(R, a, b, k, rel=False, Rb=None):
    """paired bootstrap of RMSE(a) - RMSE(b) (relative to RMSE(b) if rel), a, b = (selector, inference)."""
    ba, pa, n = R.boot_rmse(R.vec(*a, k)); bb, pb, _ = (Rb or R).boot_rmse((Rb or R).vec(*b, k))
    d = (ba / bb - 1) if rel else (ba - bb)
    pt = (pa / pb - 1) if rel else (pa - pb)
    return pt, ci(d), d, pa, pb, n


def two_sided_p(d):
    return float(min(1.0, (2 * min((d <= 0).sum(), (d >= 0).sum()) + 1) / (len(d) + 1)))


# ====================================================================================================== curves
if want('curves'):
    rows = []
    for (mat, split), R in runs.items():
        for (s, i), _ in R.pm.groupby(['selector', 'inference']):
            for k in R.ks(s, i):
                b, p, n = R.boot_rmse(R.vec(s, i, k))
                rows.append(dict(matrix=mat, split_type=split, selector=s, inference=i, k=k, rmse_std=p, ci_lo=ci(b)[0], ci_hi=ci(b)[1], n_models=n, n_splits=R.n_splits))
    write('r5_curves.csv', pd.DataFrame(rows), [META, 'test RMSE (standardised units) of every selector x inference x k on the fresh splits (random seeds 100+, family seeds 3000+); k = 0 is the history mean, selector all = every candidate benchmark observed (floor)',
                                                 'inferences: fa = factor posterior mean, ridge, knn, stack = convex combination of the three fitted per k on cross-fitted history models, avg3 = equal weights, bestcv = the member with the lowest cross-fitted history error, pcfa / pcfa_gs = pattern-conditional factor model with its own / the global selection (B only); selector bagged = bagged greedy A'])

# ====================================================================================================== F2 paired family + exploratory comparisons
F2 = []
if want('paired') or want('verdicts') or want('stack'):
    for (mat, split), R in runs.items():
        random_split = split == 'random'
        ks_all = R.ks('greedyA', 'fa')

        def add(hyp, a, b, k, fam, rel=False, margin=None, note=''):
            pt, (lo, hi), d, pa, pb, n = diff(R, a, b, k, rel=rel)
            if margin is None:
                p = two_sided_p(d)
            else:
                p = float((np.sum(d >= margin) + 1) / (len(d) + 1))          # one-sided non-inferiority: H0 relative difference >= margin
            F2.append(dict(hypothesis=hyp, family=fam, matrix=mat, split_type=split, k=k, a='/'.join(a), b='/'.join(b), rmse_a=pa, rmse_b=pb,
                           diff=pt, ci_lo=lo, ci_hi=hi, upper95=float(np.nanpercentile(d, 95)), margin=margin if margin is not None else np.nan, relative=rel, p_raw=p, n_models=n, note=note))
        for k in ks_all:
            primary = random_split and mat in ('mteb_A', 'mteb_B') and k in F2K
            # H6: stack vs FA, stack vs ridge
            for m in ('fa', 'ridge'):
                add('H6', ('greedyA', 'stack'), ('greedyA', m), k, 'F2' if primary else 'exploratory')
            for m in ('knn', 'avg3', 'bestcv'):
                if len(R.pm[(R.pm.selector == 'greedyA') & (R.pm.inference == m) & (R.pm.k == k)]):
                    add('H6-extra', ('greedyA', 'stack'), ('greedyA', m), k, 'exploratory')
            # H10: bagged vs plain greedy (factor posterior), non-inferiority margin +1% of RMSE
            if len(R.pm[(R.pm.selector == 'bagged') & (R.pm.k == k)]):
                prim10 = random_split and mat in ('mteb_A', 'mteb_B') and k in (5, 12)
                add('H10', ('bagged', 'fa'), ('greedyA', 'fa'), k, 'F2' if prim10 else 'exploratory', rel=True, margin=0.01, note='non-inferiority, one-sided')
                add('H10-sup', ('bagged', 'fa'), ('greedyA', 'fa'), k, 'exploratory', rel=False, note='two-sided difference')
            # H9: pattern-conditional vs global FA (B)
            if mat == 'mteb_B' and len(R.pm[(R.pm.selector == 'pcsel') & (R.pm.k == k)]):
                add('H9', ('pcsel', 'pcfa'), ('greedyA', 'fa'), k, 'F2' if (random_split and k in (5, 12, 20)) else 'exploratory', note='pattern-conditional FA with its own selection vs global FA')
                if len(R.pm[(R.pm.selector == 'pcsel_K3') & (R.pm.k == k)]):
                    add('H9-K3', ('pcsel_K3', 'pcfa'), ('greedyA', 'fa'), k, 'exploratory', note='availability clusters forced to K = 3')
                add('H9-gs', ('greedyA', 'pcfa_gs'), ('greedyA', 'fa'), k, 'exploratory', note='pattern-conditional inference on the global greedy set')
# H8 (temporal): added below once the temporal files are read

# ====================================================================================================== H8 temporal
TEMP = []
TCOV = []
if want('temporal') or want('paired') or want('verdicts'):
    for mat, fn in (('mteb_A', 'A'), ('mteb_B', 'B'), ('oll_v1', 'OLL')):
        p = os.path.join(args.runs, 'temporal', fn + '.parquet')
        if not os.path.exists(p): continue
        d = pd.read_parquet(p)
        ncut = d.cut.nunique()
        pm = d.groupby(['variant', 'k', 'model'])[['mse_std', 'cov_gauss', 'cov_conf']].mean().reset_index()
        models = np.sort(pm.model.unique()); n = len(models); pos = {m: i for i, m in enumerate(models)}
        W = np.stack([np.bincount(r, minlength=n) for r in np.random.default_rng(SEED).integers(0, n, (BOOT, n))]).astype(np.float64)

        def vec(v, k, col='mse_std'):
            x = pm[(pm.variant == v) & (pm.k == k)]; out = np.full(n, np.nan); out[[pos[m] for m in x.model.values]] = x[col].values; return out

        def bmean(v):
            m = ~np.isnan(v); return (W @ np.where(m, v, 0)) / np.maximum(W @ m.astype(float), 1e-12), np.nanmean(v), int(m.sum())

        for k in F2K:
            a, b = vec('sa', k), vec('unw', k)
            m = ~np.isnan(a) & ~np.isnan(b)
            a, b = np.where(m, a, np.nan), np.where(m, b, np.nan)
            ba, pa, nn = bmean(a); bb, pb, _ = bmean(b)
            dd = np.sqrt(ba) - np.sqrt(bb)
            F2.append(dict(hypothesis='H8', family='F2', matrix=mat, split_type=f'temporal (rolling origin, {ncut} cuts)', k=k, a='sa/fa', b='unw/fa', rmse_a=math.sqrt(pa), rmse_b=math.sqrt(pb),
                           diff=math.sqrt(pa) - math.sqrt(pb), ci_lo=ci(dd)[0], ci_hi=ci(dd)[1], upper95=float(np.percentile(dd, 95)), margin=np.nan, relative=False, p_raw=two_sided_p(dd), n_models=nn,
                           note='shift-aware (recency-weighted fit, half-life by inner rolling-origin CV) minus unweighted; direction pre-declared: negative'))
            for v in ('unw', 'sa'):
                for col in ('cov_gauss', 'cov_conf'):
                    x = vec(v, k, col); bc, pc, nn = bmean(x)
                    TCOV.append(dict(matrix=mat, variant=v, k=k, interval=('gaussian posterior' if col == 'cov_gauss' else 'conformal (temporal block)'), coverage=pc, ci_lo=ci(bc)[0], ci_hi=ci(bc)[1], n_models=nn))
        for k in (0,) + tuple(F2K):
            for v in (('mean',) if k == 0 else ('unw', 'sa')):
                bm_, pm_, nn = bmean(vec(v, k)); TEMP.append(dict(matrix=mat, variant=v, k=k, rmse_std=math.sqrt(pm_), ci_lo=ci(np.sqrt(bm_))[0], ci_hi=ci(np.sqrt(bm_))[1], n_models=nn, n_cuts=ncut))
        cuts = d[d.variant.isin(['unw', 'sa'])].groupby(['cut', 'variant', 'k']).agg(rmse=('mse_std', lambda x: math.sqrt(x.mean())), cov_conf=('cov_conf', 'mean'), cov_gauss=('cov_gauss', 'mean'),
                                                                                    hl_frac=('hl_frac', 'first'), rank=('rank', 'first'), M_hist=('M_hist', 'first'), n=('model', 'size')).reset_index()
        cuts.insert(0, 'matrix', mat)
        TEMP.append(cuts)
    if TCOV and want('temporal'):
        parts = [t for t in TEMP if isinstance(t, pd.DataFrame)]
        rows = [t for t in TEMP if isinstance(t, dict)]
        write('r5_temporal.csv', pd.DataFrame(rows), [META, 'H8 rolling-origin temporal split: history = earliest c models by date, c = 0.40 ... 0.80 step 0.05 (9 cuts), test = next 15% (windows overlap, per-model values averaged over the cuts in which the model was tested)',
                                                      'unw = factor analysis with equal row weights; sa = recency-weighted (2^(-age/h), h chosen by rolling-origin CV inside the history from {inf, 1, 0.5, 0.25} x history span); both greedy A selection on the own fit, same rank, same fixed/random target sets; k = 0: history mean',
                                                      'rmse in standardised units; seeds: scripts/43_r5_temporal.py (crc32 of the cut id)'])
        write('r5_temporal_coverage.csv', pd.DataFrame(TCOV), [META, 'coverage of nominal 90% intervals on the test targets: gaussian = factor-posterior interval, conformal = absolute-residual 90% quantile from the most recent 30% of the history run as pseudo-new models on the fit of the older 70% (both variants use the temporal block, so the comparison isolates the weighting)'])
        if parts:
            write('r5_temporal_cuts.csv', pd.concat(parts, ignore_index=True), [META, 'per-cut rolling-origin values: RMSE, mean coverage (conformal / gaussian), chosen half-life fraction (inf = equal weights), likelihood-selected rank, history size, rows'])

# ====================================================================================================== paired.csv (F2 with Holm) + verdicts
PAIRED = pd.DataFrame(F2)
if len(PAIRED):
    f2 = PAIRED.family == 'F2'
    PAIRED.loc[f2, 'p_holm'] = holm(PAIRED.loc[f2, 'p_raw'].values)
    PAIRED['holm_reject_0.05'] = PAIRED.p_holm < 0.05
    PAIRED['n_f2'] = int(f2.sum())
if want('paired') and len(PAIRED):
    write('r5_paired.csv', PAIRED, [META, 'paired bootstrap differences of RMSE (a - b), standardised units; relative = True: RMSE(a) / RMSE(b) - 1.  family F2: the 28 pre-declared comparisons (H6: stack vs FA and vs ridge on A and B random splits at k in {2,5,12}; H8: shift-aware vs unweighted on A, B, OLL; H9: pattern-conditional vs global FA on B at k in {5,12,20}; H10: bagged vs plain greedy non-inferiority on A and B at k in {5,12}); Holm over the family (p_holm)',
                                    'p_raw: two-sided bootstrap p for superiority comparisons; for margin rows (H10) one-sided p of H0 relative difference >= margin (0.01); upper95 = 95th percentile of the bootstrap difference (one-sided upper bound)',
                                    'everything not in F2 is exploratory (family column); n_f2 = size of the family as exported (28 when every run is present)'])

# ====================================================================================================== H6 non-inferiority vs best single member
if want('stack') and runs:
    rows = []
    for (mat, split), R in runs.items():
        for k in R.ks('greedyA', 'stack'):
            mem = {m: R.boot_rmse(R.vec('greedyA', m, k))[1] for m in ('fa', 'ridge', 'knn')}
            best = min(mem, key=mem.get)
            pt, (lo, hi), d, ps, pb, n = diff(R, ('greedyA', 'stack'), ('greedyA', best), k, rel=True)
            cal = R.cal[R.cal.k == k] if len(R.cal) else pd.DataFrame()
            rows.append(dict(matrix=mat, split_type=split, k=k, best_member=best, rmse_fa=mem['fa'], rmse_ridge=mem['ridge'], rmse_knn=mem['knn'], rmse_stack=ps,
                             stack_over_best_minus_1=pt, ci_lo=lo, ci_hi=hi, upper95=float(np.percentile(d, 95)), non_inferior_1pct=bool(np.percentile(d, 95) < 0.01),
                             mean_w_fa=float(cal.w_fa.mean()) if len(cal) else np.nan, mean_w_ridge=float(cal.w_ridge.mean()) if len(cal) else np.nan, mean_w_knn=float(cal.w_knn.mean()) if len(cal) else np.nan,
                             n_models=n))
    write('r5_stack.csv', pd.DataFrame(rows), [META, 'H6: the stacked predictor against the best single member (FA, ridge, kNN; best = lowest pooled test RMSE at that k, chosen ex post, which favours the member) on the fresh splits; relative RMSE difference stack/best - 1 with the percentile interval and the one-sided 95% upper bound; non_inferior_1pct: upper95 < 0.01',
                                           'w_*: mean over splits of the simplex stack weights fitted per k on the cross-fitted history (5 folds), history rows only'])

# ====================================================================================================== calibration summary
if want('calibration') and runs:
    rows = []
    for (mat, split), R in runs.items():
        if not len(R.cal): continue
        num = [c for c in R.cal.columns if R.cal[c].dtype.kind == 'f']
        g = R.cal.groupby('k')[num].mean().reset_index()
        g.insert(0, 'split_type', split); g.insert(0, 'matrix', mat); g['n_splits'] = R.cal.groupby('k').size().values
        rows.append(g)
    write('r5_calibration.csv', pd.concat(rows, ignore_index=True), [META, 'mean over splits of the history-only calibration quantities per k: a_* = (cross-fitted pseudo-run MSE) / (closed-form forecast of the fold fit); cal_* = a_k x forecast of the full-history fit, made non-increasing in k by isotonic regression; up80 = 80% bootstrap upper bound of the pseudo-run mean MSE; conf90 = 90% split-conformal quantile of the pseudo-run per-model MSE; fc_plug = closed-form forecast; pseudo_mse_* = cross-fitted MSE; w_* = stack weights; MSE in standardised units'])

# ====================================================================================================== H1' (gap of the calibrated forecast) and H7 stopping
def pooled_forecast(R, k, col, inf='fa', sel='greedyA'):
    """measured pooled RMSE and the forecast RMSE: per split, the forecast column of the cal file, weighted by that split's test models."""
    x = R.d[(R.d.selector == sel) & (R.d.inference == inf) & (R.d.k == k)]
    c = R.cal[R.cal.k == k].set_index('split')
    if col not in c: return np.nan, np.nan
    w = x.groupby('split').size()
    meas = math.sqrt(x.mse_std.mean())
    pred = math.sqrt(float((c.loc[w.index, col] * w).sum() / w.sum()))
    return meas, pred


if want('h1prime') and runs:
    rows = []
    for (mat, split), R in runs.items():
        if not len(R.cal): continue
        for inf, cols in (('fa', ['fc_plug' if 'fc_plug' in R.cal else 'fc_plug_fa', 'cal_fa', 'up80_fa', 'conf90_fa']), ('stack', ['cal_stack', 'up80_stack', 'conf90_stack']), ('pcfa', ['cal_pcfa']) if mat == 'mteb_B' else ('pcfa', [])):
            sel = 'pcsel' if inf == 'pcfa' else 'greedyA'
            for col in cols:
                gaps = []
                for k in KS_H1:
                    if k not in R.ks(sel, inf): continue
                    meas, pred = pooled_forecast(R, k, col, inf, sel)
                    if np.isfinite(pred): gaps.append((k, meas, pred))
                if not gaps: continue
                g = np.array([abs(p - m) / m for _, m, p in gaps])
                rows.append(dict(matrix=mat, split_type=split, inference=inf, forecast=col, ks=str([k for k, _, _ in gaps]), median_rel_gap=float(np.median(g)), max_rel_gap=float(g.max()),
                                 signed_gap_at_k=str([round((p - m) / m, 3) for _, m, p in gaps]), passes_20pct=bool(np.median(g) <= 0.20), n_splits=R.n_splits))
    write('r5_h1prime.csv', pd.DataFrame(rows), [META, "H1': median over k in {1,2,3,5,8,12,20} of |forecast RMSE - measured RMSE| / measured RMSE; forecast = the history-only calibrated forecast (cal_*: a_k x closed form, isotonic in k), the closed-form plug-in (fc_plug*), the 80% bootstrap upper bound (up80_*, a conservative forecast) or the conformal quantile (conf90_*, a 90% bound on per-model MSE, not a mean forecast)",
                                              "measured = pooled test RMSE of the same predictor (greedy A selection; pcfa: its own selection); the pre-declared test is B random, inference fa, forecast cal_fa (H9 second clause: pcfa, cal_pcfa); other rows are exploratory"])

if want('stopping') and runs:
    rows, per_split = [], []
    FLOOR_INF = ('fa', 'ridge', 'forest')
    for (mat, split), R in runs.items():
        if mat == 'mteb_B' or not len(R.cal): continue
        EF = min(R.boot_rmse(R.vec('all', i, R.ks('all', i)[0]))[1] for i in FLOOR_INF if len(R.ks('all', i)))
        for inf in ('fa', 'stack'):
            d = R.d[(R.d.selector == 'greedyA') & (R.d.inference == inf)]
            for delta in (0.10, 0.25, 0.50):
                tau = EF * (1 + delta)
                recs = []
                for s, x in d.groupby('split'):
                    c = R.cal[R.cal.split == s].set_index('k')
                    piv = x.pivot_table(index='model', columns='k', values='mse_std')
                    ks = [k for k in piv.columns if k in c.index]
                    kt90 = next((k for k in ks if (np.sqrt(piv[k]) <= tau).mean() >= 0.9), np.nan)
                    ktm = next((k for k in ks if np.sqrt(piv[k].mean()) <= tau), np.nan)
                    rules = {'model': c.fc_plug, 'conformal': c[f'conf90_{inf}'], 'calibrated': c[f'cal_{inf}'], 'calibrated_up80': c[f'up80_{inf}']}
                    for rule, stat in rules.items():
                        kh = next((k for k in ks if np.sqrt(stat[k]) <= tau), np.nan)
                        rec = dict(matrix=mat, split_type=split, inference=inf, tolerance=delta, rule=rule, split=s, k_hat=kh, k_hat_filled=kh if np.isfinite(kh) else max(ks),
                                   k_true_90=kt90, k_true_mean=ktm, tau=tau)
                        if np.isfinite(kh): rec['frac_within_tol'] = float((np.sqrt(piv[kh]) <= tau).mean()); rec['rmse_over_tau'] = float(np.sqrt(piv[kh].mean()) / tau)
                        recs.append(rec)
                Rc = pd.DataFrame(recs); per_split.append(Rc)
                for rule, y in Rc.groupby('rule'):
                    e90 = (y.k_hat_filled - y.k_true_90).abs(); em = (y.k_hat_filled - y.k_true_mean).abs()
                    row = dict(matrix=mat, split_type=split, inference=inf, rule=rule, tolerance_rel_to_floor=delta, tau_rmse_std=tau, n_splits=len(y), frac_splits_stopped=float(y.k_hat.notna().mean()),
                               median_k_hat=float(y.k_hat_filled.median()), median_k_true_90=float(y.k_true_90.median()), median_k_true_mean=float(y.k_true_mean.median()),
                               median_abs_err_true90=float(e90.median()), median_abs_err_true_mean=float(em.median()),
                               mean_frac_models_within_tol=float(y.frac_within_tol.mean()) if 'frac_within_tol' in y else np.nan,
                               mean_rmse_over_tau=float(y.rmse_over_tau.mean()) if 'rmse_over_tau' in y else np.nan)
                    if rule == 'calibrated':
                        for other in ('model', 'conformal'):
                            z = Rc[Rc.rule == other].set_index('split')
                            yy = y.set_index('split')
                            for tcol, nm in (('k_true_90', '90'), ('k_true_mean', 'mean')):
                                dlt = ((yy.k_hat_filled - yy[tcol]).abs() - (z.k_hat_filled.reindex(yy.index) - yy[tcol]).abs()).dropna()
                                row[f'median_paired_abs_err_diff_vs_{other}_true{nm}'] = float(dlt.median()) if len(dlt) else np.nan
                    rows.append(row)
    if rows:
        S = pd.DataFrame(rows)
        write('r5_stopping.csv', S, [META, 'H7 stopping rules for k on the fresh dense splits (greedy A selection; inference fa or stack): model = first k with sqrt(closed-form forecast) <= tau; conformal = first k with sqrt(90% split-conformal quantile of cross-fitted per-model MSE) <= tau; calibrated = first k with sqrt(calibrated mean-MSE forecast) <= tau; calibrated_up80 = same with the 80% bootstrap upper bound',
                                     'tau = E_F (1 + tolerance), E_F = pooled test RMSE of the best of {fa, ridge, forest} given every candidate benchmark in the fresh runs (the soft-impute floor of the first results is not in the new runs: docs/deviations.md)',
                                     'k_true_90 / k_true_mean as in stopping.csv; abs_err in k units with an unstopped split filled with the largest grid k; median_paired_abs_err_diff_vs_X_trueY: median over splits of |err(calibrated)| - |err(X)| (negative: calibrated closer)'])
        pd.concat(per_split).to_csv(os.path.join(args.out, 'r5_stopping_splits.csv'), index=False, float_format='%.6g')
        print('wrote r5_stopping_splits.csv')

# ====================================================================================================== stability (H10 Jaccard)
if want('stability') and runs:
    rows = []
    for (mat, split), R in runs.items():
        J = [i for i in R.infos.values() if 'jaccard_plain_k5' in i]
        if not J: continue
        for k in (5, 12):
            p = np.array([i[f'jaccard_plain_k{k}'] for i in J]); b = np.array([i[f'jaccard_bagged_k{k}'] for i in J])
            rng = np.random.default_rng(SEED); idx = rng.integers(0, len(J), (BOOT, len(J)))
            ratio = b[idx].mean(1) / np.maximum(p[idx].mean(1), 1e-9)
            rows.append(dict(matrix=mat, split_type=split, k=k, jaccard_plain=float(p.mean()), jaccard_bagged=float(b.mean()), ratio_of_means=float(b.mean() / p.mean()), ratio_ci_lo=ci(ratio)[0], ratio_ci_hi=ci(ratio)[1],
                             passes_2x=bool(b.mean() >= 2 * p.mean()), n_splits=len(J), resamples_per_split=int(J[0].get('nres', 0))))
    pB = os.path.join(args.runs, 'stab_B.json')
    if os.path.exists(pB):
        J = pd.DataFrame(json.load(open(pB)))
        for k, x in J.groupby('k'):
            p_, b_ = x.jaccard_plain.values, x.jaccard_bagged.values
            rows.append(dict(matrix='mteb_B', split_type='random (fold 0 of each repeat; per-model Jaccard over history subsamples)', k=int(k), jaccard_plain=float(p_.mean()), jaccard_bagged=float(b_.mean()), ratio_of_means=float(b_.mean() / p_.mean()),
                             ratio_ci_lo=np.nan, ratio_ci_hi=np.nan, passes_2x=bool(b_.mean() >= 2 * p_.mean()), n_splits=len(x), resamples_per_split=int(x.nres.iloc[0])))
    if rows:
        write('r5_stability.csv', pd.DataFrame(rows), [META, 'H10 stability: mean pairwise Jaccard of the selected sets over history resamples (80% subsamples without replacement, nres per split), plain greedy A vs bagged greedy (30 bootstrap refits per subsample); ratio_of_means with a bootstrap interval over splits'])

# ====================================================================================================== H5' synthetic + real rank
if want('synthetic'):
    p = os.path.join(args.runs, 'synth', 'h5p.parquet')
    if os.path.exists(p):
        d = pd.read_parquet(p)
        rows = []
        rng = np.random.default_rng(SEED)
        for (kind, mode, M, snr, k), x in d.groupby(['kind', 'rank_mode', 'M', 'snr', 'k']):
            meas = x.measured.values
            bm = np.sqrt(meas[rng.integers(0, len(meas), (BOOT, len(meas)))].mean(1))
            row = dict(spectrum=kind.replace('_uneq', ''), unequal_psi=kind.endswith('_uneq'), M=M, N=80, snr=snr, k=k, rank_mode=mode, n_replicates=len(x), measured_rmse=float(np.sqrt(meas.mean())),
                       measured_lo=float(np.percentile(bm, 2.5)), measured_hi=float(np.percentile(bm, 97.5)), r_hat_mean=float(x.r_hat.mean()), rank_eff_spike_mean=float(x.rank_eff_spike.mean()))
            for c in ('p_plugin', 'p_spike', 'p_bayes'):
                v = float(np.sqrt(x[c].mean())); g = abs(v - row['measured_rmse']) / row['measured_rmse']
                row[c[2:] + '_rmse'] = v; row[c[2:] + '_gap'] = g; row[c[2:] + '_h5_pass'] = bool(g <= 0.10)
                if M == 500: row[c[2:] + '_within_ci'] = bool(row['measured_lo'] <= v <= row['measured_hi'])
            rows.append(row)
        S = pd.DataFrame(rows)
        write('r5_synthetic.csv', S, [META, "H5' synthetic grid on fresh draws (seed key 'r5-<kind>-<M>-<snr>-<rep>', 30 replicates per cell), same cells, k grid, N = 80, 400 fresh test rows per replicate and measurement as synthetic.csv",
                                       'spike = prediction from the data and the fitted noise only (spike-inversion rho_hat with overlap shrinkage and the unresolved-energy term, src/r5.py spike_forecast); plugin = closed form at the fitted parameters; bayes = true parameters (reference)',
                                       '*_gap relative RMSE gap to measured, *_h5_pass gap <= 10%; rank_eff_spike_mean: mean number of spikes above the bulk edge'])
        out = []
        for mode in S.rank_mode.unique():
            for incl in (False, True):
                x = S[S.rank_mode == mode] if incl else S[(S.rank_mode == mode) & (~S.unequal_psi)]
                for c in ('plugin', 'spike', 'bayes'):
                    out.append(dict(rank_mode=mode, includes_unequal_psi_cells=incl, prediction=c, n_pairs=len(x), frac_pass=float(x[c + '_h5_pass'].mean()), H5_passes=bool(x[c + '_h5_pass'].mean() >= 0.90),
                                    frac_M500_within_ci=float(x[c + '_within_ci'].dropna().mean()) if c + '_within_ci' in x else np.nan))
        write('r5_synthetic_summary.csv', pd.DataFrame(out), [META, "H5' as pre-declared: share of (cell, k) pairs with relative RMSE gap <= 10% must be >= 90% on the full grid including the unequal-psi cells, for CV and true rank; spike is the tested prediction, plugin and bayes are references"])
    rows = []
    for nm, fn in (('mteb_A', 'rank_A.csv'), ('oll_v1', 'rank_OLL.csv')):
        p = os.path.join(args.runs, fn)
        if os.path.exists(p): rows.append(pd.read_csv(p))
    if rows:
        Rk = pd.concat(rows, ignore_index=True)
        g = Rk.groupby(['matrix', 'M']).agg(N=('N', 'first'), threshold_sqrt_N_over_M=('c', lambda c: float(np.sqrt(c.iloc[0]))), r_lik_median=('r_lik', 'median'), r_lik_min=('r_lik', 'min'), r_lik_max=('r_lik', 'max'),
                                              rank_eff_spike_median=('rank_eff_spike', 'median'), r_rmse12_median=('r_rmse12', 'median'), r_rmse12_min=('r_rmse12', 'min'), r_rmse12_max=('r_rmse12', 'max'),
                                              frac_fail_vs_lik=('fail_vs_lik', 'mean'), frac_fail_vs_rmse12=('fail_vs_rmse12', 'mean'), n_reps=('rep', 'nunique')).reset_index()
        write('r5_rank.csv', g, [META, "H5' real: the H1 rank clause (|rank_eff - reference| > 1 if reference <= 3, > 2 otherwise) with rank_eff = number of spikes above the bulk edge after spike inversion (noise scale from the bulk median of the whitened spectrum), against (i) the held-out-likelihood rank (5-fold) and (ii) the rank minimising the held-out RMSE of FA with greedy-A sets at k = 12 (fixed random 25% targets; all other models held out, at most 300)",
                                 'fresh history draws default_rng(5000+rep) (the earlier rank.csv used 300+rep); frac_fail_*: share of replicates in which the clause fails'])
        Rk.to_csv(os.path.join(args.out, 'r5_rank_replicates.csv'), index=False, float_format='%.6g')

print('done')
