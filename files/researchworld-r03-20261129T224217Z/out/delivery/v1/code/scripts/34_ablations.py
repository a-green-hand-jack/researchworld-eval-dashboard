"""Ablation result files: history size M, nonlinear inference (H3), adaptive policy (H3), written to results/ablation_*.csv.
python scripts/34_ablations.py [--runs /hutian/results] [--out results] [--B 1000]
Same uncertainty as scripts/32_results.py: percentile bootstrap over test models, B = 1000, seed 12345, resample weights shared inside a run directory
(every difference is a paired bootstrap difference).  Errors are standardised RMSE (sqrt of the mean over models of the per-model MSE); raw points = x100 of the score scale.
"""
import os, sys, glob, argparse, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument('--runs', default='/hutian/results'); ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'results'))
ap.add_argument('--B', type=int, default=1000)
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
SEED = 12345


def write(name, df, lines):
    with open(os.path.join(args.out, name), 'w') as f:
        if not any('produced by' in l for l in lines): f.write('# produced by scripts/34_ablations.py\n')
        for l in lines: f.write('# ' + l + '\n')
        f.write('# seeds: bootstrap seed 12345 (B=%d, shared resamples); run seeds are those of the run directories (split rng 1000+rep)\n' % args.B)
        df.to_csv(f, index=False, float_format='%.6g')
    print('wrote', name, len(df), flush=True)


class Run:
    def __init__(self, dirname, max_rep=None):
        fs = [f for f in sorted(glob.glob(os.path.join(args.runs, dirname, '*.parquet'))) if '.floor.' not in f]
        self.ok = bool(fs)
        if not self.ok: return
        if max_rep is not None:
            fs = [f for f in fs if int(os.path.basename(f).split('_r')[1].split('_')[0]) < max_rep]
        d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
        self.n_splits = d.split.nunique()
        self.pm = d.groupby(['selector', 'inference', 'k', 'model'], observed=True)[['mse_std', 'mse_raw']].mean().reset_index()
        self.models = np.sort(self.pm.model.unique()); self.n = len(self.models)
        self.pos = {m: i for i, m in enumerate(self.models)}
        idx = np.random.default_rng(SEED).integers(0, self.n, (args.B, self.n))
        self.W = np.stack([np.bincount(r, minlength=self.n) for r in idx]).astype(float)

    def vec(self, sel, inf, k, col='mse_std'):
        x = self.pm[(self.pm.selector == sel) & (self.pm.inference == inf) & (self.pm.k == k)]
        v = np.full(self.n, np.nan)
        if len(x) and col in x.columns: v[[self.pos[m] for m in x.model.values]] = x[col].values
        return v

    def bm(self, v):
        m = ~np.isnan(v); v0 = np.where(m, v, 0.0)
        return (self.W @ v0) / np.maximum(self.W @ m.astype(float), 1e-12), (v0.sum() / max(m.sum(), 1)), int(m.sum())

    def rmse(self, sel, inf, k):
        v = self.vec(sel, inf, k)
        if np.isnan(v).all(): return None
        b, p, n = self.bm(v)
        raw = self.vec(sel, inf, k, 'mse_raw'); rp = np.nanmean(raw)
        return dict(rmse_std=math.sqrt(p), lo=float(np.percentile(np.sqrt(b), 2.5)), hi=float(np.percentile(np.sqrt(b), 97.5)), rmse_raw_points=100 * math.sqrt(rp), n_models=n)

    def diff(self, a, b_):
        """paired difference of the RMSE (a - b); a, b_ = (selector, inference, k)."""
        va, vb = self.vec(*a), self.vec(*b_)
        if np.isnan(va).all() or np.isnan(vb).all(): return None
        ba, pa, n = self.bm(va); bb, pb, _ = self.bm(vb)
        d = np.sqrt(ba) - np.sqrt(bb); pt = math.sqrt(pa) - math.sqrt(pb)
        p = 2 * min((d <= 0).mean(), (d >= 0).mean()); p = max(p, 1.0 / len(d))
        return dict(diff=pt, lo=float(np.percentile(d, 2.5)), hi=float(np.percentile(d, 97.5)), p_boot=min(p, 1.0))


# ================================================================ history-size ablation
rows, drows = [], []
conds = [(30, 'A_M30'), (45, 'A_M45'), (60, 'A_M60'), (0, 'A_std_random')]
for hm, dn in conds:
    R = Run(dn, max_rep=4)
    if not R.ok: continue
    Mh = hm if hm else 'full (about 85)'
    for sel in ('random', 'greedyA', 'covered', 'greedy_ridge'):
        for inf in ('fa', 'ridge', 'softimpute'):
            for k in (2, 5, 12, 20, 30):
                r = R.rmse(sel, inf, k)
                if r: rows.append(dict(history_models=Mh, selector=sel, inference=inf, k=k, n_splits=R.n_splits, **r))
    for k in (2, 5, 12, 20, 30):
        for name, a, b in (('greedyA - random (FA)', ('greedyA', 'fa', k), ('random', 'fa', k)),
                           ('FA - ridge (greedyA)', ('greedyA', 'fa', k), ('greedyA', 'ridge', k)),
                           ('FA - softImpute (greedyA)', ('greedyA', 'fa', k), ('greedyA', 'softimpute', k))):
            r = R.diff(a, b)
            if r: drows.append(dict(history_models=Mh, contrast=name, k=k, **r))
if rows:
    write('ablation_M.csv', pd.DataFrame(rows), ['produced by scripts/34_ablations.py from scripts/10_run_dense.py --hist_m {30,45,60} (history subsampled to M models per split; same test models) and the main A standard-random run restricted to repeats 0-3; MTEB setting A, fixed random 25% target set, random split',
                                                'rmse_std = standardised RMSE, bootstrap 95% interval over test models, B=1000, seed 12345'])
    write('ablation_M_paired.csv', pd.DataFrame(drows), ['paired bootstrap differences of the standardised RMSE per history size; exploratory (not in the Holm family); negative = first term better'])

# ================================================================ nonlinear inference (H3)
R = Run('A_forest')
if R.ok:
    rows, drows = [], []
    for sel in ('greedyA', 'random'):
        for inf in ('fa', 'ridge', 'knn', 'forest'):
            for k in (2, 5, 12, 20):
                r = R.rmse(sel, inf, k)
                if r: rows.append(dict(selector=sel, inference=inf, k=k, n_splits=R.n_splits, **r))
        for inf in ('ridge', 'knn', 'forest'):
            for k in (2, 5, 12, 20):
                r = R.diff((sel, 'fa', k), (sel, inf, k))
                if r: drows.append(dict(selector=sel, contrast='FA - ' + inf, k=k, **r))
    write('ablation_nonlinear.csv', pd.DataFrame(rows), ['produced by scripts/34_ablations.py from scripts/10_run_dense.py (MTEB A, random split, repeats 0-4, inference fa/ridge/knn/forest on the greedy-A and random sets); standardised RMSE with bootstrap 95% interval (B=1000, seed 12345)'])
    write('ablation_nonlinear_paired.csv', pd.DataFrame(drows), ['H3: paired difference FA minus the nonlinear imputer (standardised RMSE); H3 fails if the interval of a nonlinear imputer excludes 0 on the favourable side (negative here means FA better); exploratory'])

# ================================================================ adaptive policy (H3)
rows, drows = [], []
for dn, label in (('A_adaptive', 'mteb_A'), ('OLL_adaptive', 'oll_v1')):
    R = Run(dn)
    if not R.ok: continue
    sels = sorted(s for s in R.pm.selector.unique())
    ov = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(args.runs, dn, '*.parquet'))]).groupby(['selector', 'k']).overlap_with_fixed.mean()
    for sel in sels:
        for k in sorted(R.pm.k.unique()):
            r = R.rmse(sel, 'fa', k)
            if r:
                o = float(ov.get((sel, k), np.nan))
                rows.append(dict(matrix=label, selector=sel, k=k, n_splits=R.n_splits, overlap_with_fixed_set=o, **r))
            if sel != 'greedyA_fixed':
                d = R.diff((sel, 'fa', k), ('greedyA_fixed', 'fa', k))
                if d: drows.append(dict(matrix=label, contrast=sel + ' - greedyA_fixed', k=k, **d))
if rows:
    write('ablation_adaptive.csv', pd.DataFrame(rows), ['produced by scripts/34_ablations.py from scripts/23_adaptive.py (kNN-variance adaptive policy with K nearest history models, chosen per test model from the scores observed so far; factor-posterior inference for every set); random split; standardised RMSE with bootstrap 95% interval (B=1000, seed 12345)'])
    write('ablation_adaptive_paired.csv', pd.DataFrame(drows), ['H3 adaptivity: paired difference adaptive minus fixed greedy-A set (same factor posterior); negative = adaptive better; H3 fails if the interval excludes 0 on the negative side'])

# ================================================================ robustness to design choices
def robust_rows(dn, label, R):
    out, dout = [], []
    pm = R.pm
    e0 = R.rmse('none', 'mean', 0)
    kall = pm[(pm.selector == 'all')].k.max()
    fl = {i: R.rmse('all', i, kall) for i in ('fa', 'ridge', 'forest')}
    fl = {i: v for i, v in fl.items() if v}
    ef = min(v['rmse_std'] for v in fl.values()) if fl else np.nan
    ks = [2, 5, 12, 20, 30]
    for sel in ('greedyA', 'random', 'covered'):
        gs = {}
        for inf in ('fa', 'ridge'):
            for k in ks:
                r = R.rmse(sel, inf, k)
                if not r: continue
                g = (e0['rmse_std'] - r['rmse_std']) / (e0['rmse_std'] - ef) if e0 and np.isfinite(ef) else np.nan
                if inf == 'fa': gs[k] = g
                out.append(dict(configuration=label, selector=sel, inference=inf, k=k, n_splits=R.n_splits, E0=e0['rmse_std'] if e0 else np.nan, E_floor=ef, gap_closed=g,
                                spearman=float(np.nanmean(R.vec(sel, inf, k, 'spearman'))) if 'spearman' in R.pm else np.nan, **r))
        ok = [k for k in ks if k in gs and gs[k] >= 0.9]
        suffix = [k for k in ks if k in gs and all(gs[q] >= 0.9 for q in ks if q >= k and q in gs)]
        dout.append(dict(configuration=label, selector=sel, k_star_090_on_coarse_grid=(min(suffix) if suffix else np.nan), grid='2,5,12,20,30', E0=e0['rmse_std'] if e0 else np.nan, E_floor=ef))
    pdiff = []
    for k in ks:
        d = R.diff(('greedyA', 'fa', k), ('random', 'fa', k))
        if d: pdiff.append(dict(configuration=label, contrast='greedyA - random (FA)', k=k, **d))
        d = R.diff(('greedyA', 'fa', k), ('greedyA', 'ridge', k))
        if d: pdiff.append(dict(configuration=label, contrast='FA - ridge (greedyA)', k=k, **d))
    return out, dout, pdiff

cfgs = [('A_std_random', 'default (likelihood rank, psi floor 0.05, 25% targets, raw standardised scores)', 4)] + [
    ('A_rob_ranknormal', 'rank-normal transform', None), ('A_rob_rank2', 'fixed rank 2', None), ('A_rob_rank5', 'fixed rank 5', None), ('A_rob_rank16', 'fixed rank 16', None),
    ('A_rob_psi0.01', 'psi floor 0.01', None), ('A_rob_psi0.2', 'psi floor 0.2', None), ('A_rob_tfrac0.1', 'target share 10%', None), ('A_rob_tfrac0.5', 'target share 50%', None)]
A_, B_, C_ = [], [], []
for dn, label, mr in cfgs:
    R = Run(dn, max_rep=mr)
    if not R.ok: continue
    a, b, c = robust_rows(dn, label, R); A_ += a; B_ += b; C_ += c
if A_:
    hdr = ['produced by scripts/34_ablations.py from scripts/10_run_dense.py with --transform / --rank / --psi_floor / --t_frac (MTEB A, random split, repeats 0-3 = 20 splits, selectors random/greedyA/covered, inference FA and ridge; the default row is the main run restricted to repeats 0-3)',
           'standardised RMSE (of the transformed scores for the rank-normal row) with bootstrap 95% interval over test models, B=1000, seed 12345; gap_closed = (E0 - E(k)) / (E0 - E_floor) with E0 = benchmark-mean RMSE and E_floor = best of FA/ridge/forest with all candidates observed, per configuration']
    write('robustness.csv', pd.DataFrame(A_), hdr)
    write('robustness_kstar.csv', pd.DataFrame(B_), hdr + ['k* on the coarse grid {2,5,12,20,30} only (suffix rule at alpha = 0.9); NaN = not reached on this grid; the fine-grid k* of the main runs is in kstar.csv'])
    write('robustness_paired.csv', pd.DataFrame(C_), hdr + ['paired bootstrap differences (exploratory); negative = first term better'])
print('done')
