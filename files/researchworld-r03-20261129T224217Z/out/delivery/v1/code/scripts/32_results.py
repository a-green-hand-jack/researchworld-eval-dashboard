"""Turn the run directories into the delivered result files (results/*.csv).  Every file starts with comment lines naming the
script, the inputs and the seed; read with pandas.read_csv(path, comment='#').

python scripts/32_results.py [--runs /hutian/results] [--out results] [--only curves,kstar,paired,...]

Uncertainty everywhere: percentile bootstrap over TEST MODELS (unit of replication), B = 1000 resamples, seed 12345; per-model
values are first averaged over every split (and random-selector draw) in which the model was held out.  The resamples are shared
within a run, so every difference is a paired bootstrap difference.  Multiplicity: Holm over the 24 pre-declared comparisons
(`paired.csv`, family == 'primary'); everything else is labelled exploratory (Holm inside its own family, reported separately).
"""
import os, sys, glob, json, argparse, itertools, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from stats import holm

ap = argparse.ArgumentParser()
ap.add_argument('--runs', default='/hutian/results'); ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'results'))
ap.add_argument('--only', default='')
ap.add_argument('--B', type=int, default=1000)
ap.add_argument('--common_B', type=int, default=0, help='Setting B only: restrict every k to the test models that have a greedy-A/FA result at this k (models with >= k candidate benchmarks), '
                'so the curves compare the same models across k; files get the suffix _B_common')
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
ONLY = set(args.only.split(',')) if args.only else None
SEED, BOOT, SCALE = 12345, args.B, 100.0
KS_H1 = [1, 2, 3, 5, 8, 12, 20]
KS_PRIMARY = [2, 5, 12]
NUM = ['mse_std', 'mae_std', 'mse_raw', 'spearman', 'pair_acc', 'tq_tp', 'tq_fp', 'tq_fn', 't10_tp', 't10_fp', 't10_fn', 'cover90',
       'cover90_conf', 'width90', 'cost', 'cost_total', 'pred_mse_fa', 'pred_mse_corr', 'bound_mse']

# (matrix, setting, split_type, mode) -> run directory
RUNS = {
    ('mteb', 'A', 'random', 'standard'): 'A_std_random', ('mteb', 'A', 'random', 'group'): 'A_group_random',
    ('mteb', 'A', 'family', 'standard'): 'A_std_family', ('mteb', 'A', 'temporal', 'standard'): 'A_std_temporal',
    ('mteb', 'B', 'random', 'standard'): 'B_std_random', ('mteb', 'B', 'random', 'group'): 'B_group_random',
    ('mteb', 'B', 'family', 'standard'): 'B_std_family', ('mteb', 'B', 'temporal', 'standard'): 'B_std_temporal',
    ('oll_v1', 'dense', 'random', 'standard'): 'OLL_std_random', ('oll_v1', 'dense', 'family', 'standard'): 'OLL_std_family',
    ('oll_v1', 'dense', 'temporal', 'standard'): 'OLL_std_temporal',
}


def header(name, lines):
    p = os.path.join(args.out, name)
    return p, ''.join('# ' + l + '\n' for l in lines)


def write(name, df, lines):
    if args.common_B:
        name = name.replace('.csv', '_B_common.csv'); lines = list(lines) + ['TEST SET: Setting B restricted to the test models with at least %d candidate benchmarks (the models evaluated at every k up to %d); one fixed set across k' % (args.common_B, args.common_B)]
    p, h = header(name, lines)
    with open(p, 'w') as f:
        f.write(h)
        df.to_csv(f, index=False, float_format='%.6g')
    print('wrote', name, len(df), flush=True)


def load(dirname):
    d = os.path.join(args.runs, dirname)
    fs = [f for f in sorted(glob.glob(os.path.join(d, '*.parquet'))) if '.floor.' not in f]
    if not fs: return None
    df = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    df['group'] = df['group'].fillna('')
    for c in df.columns:                                   # memory: the exporter holds every run at once on a 4 GB job
        if df[c].dtype == object: df[c] = df[c].astype('category')
        elif df[c].dtype == np.float64: df[c] = df[c].astype(np.float32)
    infos = {os.path.basename(f)[:-8]: json.load(open(f[:-8] + '.info.json')) for f in fs if os.path.exists(f[:-8] + '.info.json')}
    return df, infos


class Run:
    """One run directory: per-model table and the shared bootstrap weights."""
    def __init__(self, key, dirname):
        self.key = key
        got = load(dirname)
        self.ok = got is not None
        if not self.ok: return
        self.d, self.infos = got
        num = [c for c in NUM if c in self.d.columns]
        keys = ['group', 'selector', 'inference', 'k', 'model']
        self.pm = self.d.groupby(keys, observed=True)[num].mean().astype(np.float64).reset_index()
        if args.common_B:
            keep = set(self.pm[(self.pm.selector == 'greedyA') & (self.pm.inference == 'fa') & (self.pm.k == args.common_B)].model)
            self.pm = self.pm[self.pm.model.isin(keep)].reset_index(drop=True)
            self.d = self.d[self.d.model.isin(keep)]
        self.models = np.sort(self.pm.model.unique())
        self.n = len(self.models)
        self.pos = {m: i for i, m in enumerate(self.models)}
        rng = np.random.default_rng(SEED)
        idx = rng.integers(0, self.n, (BOOT, self.n))
        self.W = np.stack([np.bincount(r, minlength=self.n) for r in idx]).astype(np.float64)       # (B, n) resample counts
        self._cache = {}
        self.groups = sorted(self.pm.group.unique())
        self.n_splits = self.d.split.nunique()

    def vec(self, group, sel, inf, k, col):
        """per-model values aligned to self.models (NaN where the model has none)."""
        ck = (group, sel, inf, k, col)
        if ck not in self._cache:
            x = self.pm[(self.pm.group == group) & (self.pm.selector == sel) & (self.pm.inference == inf) & (self.pm.k == k)]
            v = np.full(self.n, np.nan)
            if len(x) and col in x.columns: v[[self.pos[m] for m in x.model.values]] = x[col].values
            self._cache[ck] = v
        return self._cache[ck]

    def floor_vec(self, group, inf, col):
        """per-model value of the all-candidates floor: selector 'all' is logged at k = (number of candidates of the model), which differs between models in
        Setting B, so the value is read at each model's own k (a model has one k) instead of at the smallest k of the run."""
        ck = ('floor', group, inf, col)
        if ck not in self._cache:
            x = self.pm[(self.pm.group == group) & (self.pm.selector == 'all') & (self.pm.inference == inf)]
            x = x.groupby('model')[col].mean() if col in x.columns else x.groupby('model').size() * np.nan
            v = np.full(self.n, np.nan)
            v[[self.pos[m] for m in x.index]] = x.values
            self._cache[ck] = v
        return self._cache[ck]

    def boot_mean(self, v):
        m = ~np.isnan(v)
        v0 = np.where(m, v, 0.0)
        den = self.W @ m.astype(float)
        return (self.W @ v0) / np.maximum(den, 1e-12), v0.sum() / max(m.sum(), 1), int(m.sum())

    def boot_rmse(self, v):
        b, p, n = self.boot_mean(v)
        return np.sqrt(b), math.sqrt(max(p, 0.0)), n

    def ks(self, group, sel, inf):
        x = self.pm[(self.pm.group == group) & (self.pm.selector == sel) & (self.pm.inference == inf)]
        return sorted(x.k.unique())


def ci(b):
    return float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))


def f1_from(v_tp, v_fp, v_fn, R):
    """pooled F1 (bootstrap by model)."""
    tp, p, _ = R.boot_mean(v_tp); fp, _, _ = R.boot_mean(v_fp); fn, _, _ = R.boot_mean(v_fn)
    b = 2 * tp / np.maximum(2 * tp + fp + fn, 1e-12)
    pt = 2 * np.nanmean(v_tp) / max(2 * np.nanmean(v_tp) + np.nanmean(v_fp) + np.nanmean(v_fn), 1e-12)
    return pt, b


def meta_lines(extra=()):
    return ['produced by scripts/32_results.py (git commit recorded in README.md), bootstrap seed %d, B=%d resamples of test models' % (SEED, BOOT)] + list(extra)


runs = {}
for key, dn in RUNS.items():
    if args.common_B and key[1] != 'B': continue
    r = Run(key, dn)
    if r.ok: runs[key] = r
print('runs loaded:', {k: (v.n, v.n_splits) for k, v in runs.items()}, flush=True)


def want(name): return ONLY is None or name in ONLY


# ====================================================================================================== curves
METRICS = ['rmse', 'rmse_points', 'mae', 'spearman', 'pair_acc', 'top10_f1', 'topq_f1', 'cover90', 'cover90_conf']
if want('curves'):
    rows = []
    for key, R in runs.items():
        mat, setting, split, mode = key
        for (g, s, i, k), x in R.pm.groupby(['group', 'selector', 'inference', 'k'], observed=True):
            tgt = ('random25' if mode == 'standard' else 'group:' + g)
            base = dict(matrix=mat, setting=setting, split_type=split, target=tgt, selector=s, inference=i, k=k)
            def vv(col): return R.vec(g, s, i, k, col)
            def put(metric, pt, b, n):
                lo, hi = ci(b) if b is not None else (np.nan, np.nan)
                rows.append(dict(base, metric=metric, value=pt, ci_lo=lo, ci_hi=hi, n_test_models=n, ci_method='percentile bootstrap over test models'))
            b, pt, n = R.boot_rmse(vv('mse_std')); put('rmse', pt, b, n)
            b, pt, n = R.boot_rmse(vv('mse_raw')); put('rmse_points', pt * SCALE, b * SCALE, n)
            for met, col in [('mae', 'mae_std'), ('spearman', 'spearman'), ('pair_acc', 'pair_acc'), ('cover90', 'cover90'), ('cover90_conf', 'cover90_conf')]:
                if col in x and x[col].notna().any():
                    b, pt, n = R.boot_mean(vv(col)); put(met, pt, b, n)
            for met, pre in [('top10_f1', 't10'), ('topq_f1', 'tq')]:
                if pre + '_tp' in x:
                    pt, b = f1_from(vv(pre + '_tp'), vv(pre + '_fp'), vv(pre + '_fn'), R); put(met, pt, b, int((~np.isnan(vv(pre + '_tp'))).sum()))
    C = pd.DataFrame(rows)
    write('curves.csv', C, meta_lines(['one row per (matrix, setting, split_type, target, selector, inference, k, metric)',
                                         'k=0 / selector none = benchmark-mean predictor; selector all = every candidate benchmark observed (empirical floor references)',
                                         'rmse in standardised units (history mean/sd per benchmark); rmse_points = raw points (scores x100)',
                                         'target random25 = a fixed random 25% of the benchmarks (never selectable, same for every selector); group:<type> = all benchmarks of one task type',
                                         'inputs: /hutian/results/<run>/ (scripts/10_run_dense.py, scripts/11_run_sparse.py)']))

# ====================================================================================================== reference curves
FLOORS = ['fa', 'ridge', 'forest', 'softimpute']
if want('reference'):
    rows = []
    for key, R in runs.items():
        mat, setting, split, mode = key
        for g in R.groups:
            tgt = ('random25' if mode == 'standard' else 'group:' + g)
            base = dict(matrix=mat, setting=setting, split_type=split, target=tgt)
            e0b, e0, n0 = R.boot_rmse(R.vec(g, 'none', 'mean', 0, 'mse_std'))
            rows.append(dict(base, kind='E0_mean_predictor', k=0, rmse=e0, lo=ci(e0b)[0], hi=ci(e0b)[1]))
            fl = {}
            for i in FLOORS:
                if (R.pm[(R.pm.group == g) & (R.pm.selector == 'all') & (R.pm.inference == i)]).empty: continue
                kk = int(R.pm[(R.pm.group == g) & (R.pm.selector == 'all') & (R.pm.inference == i)].k.median())        # median number of candidates (Setting B: one k per model)
                b, p, n = R.boot_rmse(R.floor_vec(g, i, 'mse_std'))
                fl[i] = (p, b)
                rows.append(dict(base, kind='floor_' + i, k=kk, rmse=p, lo=ci(b)[0], hi=ci(b)[1]))
            if fl:
                best = min(fl, key=lambda i: fl[i][0])
                bb = np.min(np.stack([fl[i][1] for i in fl]), 0)
                rows.append(dict(base, kind='floor_best_of(%s)' % best, k=kk, rmse=fl[best][0], lo=ci(bb)[0], hi=ci(bb)[1]))
            for k in R.ks(g, 'greedyA', 'fa'):
                b, p, n = R.boot_rmse(R.vec(g, 'greedyA', 'fa', k, 'mse_std'))
                rows.append(dict(base, kind='measured_greedyA_fa', k=k, rmse=p, lo=ci(b)[0], hi=ci(b)[1]))
                for kind, col in [('predicted_plugin', 'pred_mse_fa'), ('predicted_finiteM', 'pred_mse_corr'), ('lower_bound_fitted', 'bound_mse')]:
                    v = R.vec(g, 'greedyA', 'fa', k, col)
                    if np.isfinite(v).any():
                        b, p, n = R.boot_rmse(v)
                        rows.append(dict(base, kind=kind, k=k, rmse=p, lo=ci(b)[0], hi=ci(b)[1]))
    write('reference.csv', pd.DataFrame(rows), meta_lines(['reference curves per (matrix, setting, split_type, target): E0 (benchmark mean), empirical floors (all candidate benchmarks observed; floor_best_of = best in hindsight among the imputers: documented in docs/deviations.md),',
                                                            'measured greedy-A + factor posterior curve, its plug-in prediction, the finite-M corrected prediction (d) and the sanity lower bound (c), the last three computed from the HISTORY-fitted model']))

# ====================================================================================================== k*(alpha)
def first_ok(G, ks, alpha):
    """smallest grid k with G(k') >= alpha for every larger grid k' (suffix rule); NaN if never."""
    suf = np.minimum.accumulate(G[..., ::-1], axis=-1)[..., ::-1]
    ok = suf >= alpha
    first = np.where(ok.any(-1), ok.argmax(-1), -1)
    return np.where(first >= 0, np.asarray(ks, float)[np.maximum(first, 0)], np.nan)


def first_ok_plain(cond, ks):
    first = np.where(cond.any(-1), cond.argmax(-1), -1)
    return np.where(first >= 0, np.asarray(ks, float)[np.maximum(first, 0)], np.nan)


if want('kstar'):
    rows, grows = [], []
    for key, R in runs.items():
        mat, setting, split, mode = key
        for g in R.groups:
            tgt = ('random25' if mode == 'standard' else 'group:' + g)
            base = dict(matrix=mat, setting=setting, split_type=split, target=tgt)
            e0b, e0, _ = R.boot_rmse(R.vec(g, 'none', 'mean', 0, 'mse_std'))
            fl = {i: R.boot_rmse(R.floor_vec(g, i, 'mse_std')) for i in FLOORS if not R.pm[(R.pm.group == g) & (R.pm.selector == 'all') & (R.pm.inference == i)].empty}
            if not fl: continue
            ib = min(fl, key=lambda i: fl[i][1])
            efb = np.min(np.stack([fl[i][0] for i in fl]), 0); ef = fl[ib][1]
            pa_fl = R.boot_mean(R.floor_vec(g, ib, 'pair_acc'))
            sp_fl = R.boot_mean(R.floor_vec(g, ib, 'spearman'))
            has_struct = (e0 - ef) >= 0.10 * e0
            for (s, i), _ in R.pm[~R.pm.selector.isin(['all', 'none', 'oracle'])].groupby(['selector', 'inference']):
                ks = R.ks(g, s, i)
                if len(ks) < 3: continue
                M_mse = np.stack([R.vec(g, s, i, k, 'mse_std') for k in ks], 1)          # (n, K)
                mask = (~np.isnan(M_mse)).astype(float)
                bm = np.sqrt((R.W @ np.where(np.isnan(M_mse), 0, M_mse)) / np.maximum(R.W @ mask, 1e-12))     # (B, K)
                pm_ = np.sqrt(np.nanmean(M_mse, 0))
                den_b = np.maximum(e0b - efb, 1e-9)[:, None]
                Gb = (e0b[:, None] - bm) / den_b
                Gp = (e0 - pm_) / max(e0 - ef, 1e-9)
                for a in (0.80, 0.90, 0.95):
                    kb = first_ok(Gb, ks, a); kp = first_ok(Gp[None], ks, a)[0]
                    rows.append(dict(base, selector=s, inference=i, definition='k*_alpha', alpha=a, k_star=kp if has_struct else np.nan,
                                     ci_lo=float(np.nanpercentile(kb, 2.5)) if np.isfinite(kb).any() else np.nan,
                                     ci_hi=float(np.nanpercentile(kb, 97.5)) if np.isfinite(kb).any() else np.nan,
                                     frac_boot_reached=float(np.isfinite(kb).mean()), floor_inference=ib, E0=e0, EF=ef, structure_ok=bool(has_struct)))
                # companions: pairwise + Spearman within tolerance of the floor predictor; raw-point criterion
                PA = np.stack([R.vec(g, s, i, k, 'pair_acc') for k in ks], 1); SP = np.stack([R.vec(g, s, i, k, 'spearman') for k in ks], 1)
                def bmean(Mx):
                    m = (~np.isnan(Mx)).astype(float); return (R.W @ np.where(np.isnan(Mx), 0, Mx)) / np.maximum(R.W @ m, 1e-12)
                pab, spb = bmean(PA), bmean(SP)
                condb = (pab >= pa_fl[0][:, None] - 0.02) & (spb >= sp_fl[0][:, None] - 0.05)
                condp = ((np.nanmean(PA, 0) >= pa_fl[1] - 0.02) & (np.nanmean(SP, 0) >= sp_fl[1] - 0.05))[None]
                kb = first_ok_plain(condb, ks); kp = first_ok_plain(condp, ks)[0]
                rows.append(dict(base, selector=s, inference=i, definition='k*_pw (pairwise within 0.02, Spearman within 0.05 of floor predictor)', alpha=np.nan, k_star=kp,
                                 ci_lo=float(np.nanpercentile(kb, 2.5)) if np.isfinite(kb).any() else np.nan, ci_hi=float(np.nanpercentile(kb, 97.5)) if np.isfinite(kb).any() else np.nan,
                                 frac_boot_reached=float(np.isfinite(kb).mean()), floor_inference=ib, E0=e0, EF=ef, structure_ok=bool(has_struct)))
                RW = np.stack([R.vec(g, s, i, k, 'mse_raw') for k in ks], 1)
                rb = np.sqrt(bmean(RW)) * SCALE
                kb = first_ok_plain(rb <= 2.0, ks); kp = first_ok_plain((np.sqrt(np.nanmean(RW, 0)) * SCALE <= 2.0)[None], ks)[0]
                rows.append(dict(base, selector=s, inference=i, definition='k*_eps (raw RMSE <= 2 points)', alpha=np.nan, k_star=kp,
                                 ci_lo=float(np.nanpercentile(kb, 2.5)) if np.isfinite(kb).any() else np.nan, ci_hi=float(np.nanpercentile(kb, 97.5)) if np.isfinite(kb).any() else np.nan,
                                 frac_boot_reached=float(np.isfinite(kb).mean()), floor_inference=ib, E0=e0, EF=ef, structure_ok=bool(has_struct)))
                for j, k in enumerate(ks):
                    grows.append(dict(base, selector=s, inference=i, k=k, G=Gp[j], G_lo=float(np.percentile(Gb[:, j], 2.5)), G_hi=float(np.percentile(Gb[:, j], 97.5))))
    write('kstar.csv', pd.DataFrame(rows), meta_lines(['k*(alpha): smallest grid k with G(k\') >= alpha for all larger grid k\' (suffix rule), G(k) = (E0 - E(k)) / (E0 - E_F); alpha in {0.8, 0.9, 0.95}',
                                                       'E_F = best-in-hindsight floor among the imputers given every candidate benchmark (docs/deviations.md: the floor is per split target set, not the all-other-N-1 version)',
                                                       'k_star NaN with frac_boot_reached = 0: not reached on the grid; structure_ok False: E0 - E_F < 10% of E0, no k* reported',
                                                       'ci_lo/ci_hi: percentile interval of k* over bootstrap resamples that reach it (NaN resamples are counted in frac_boot_reached)']))
    write('gap_closed.csv', pd.DataFrame(grows), meta_lines(['G(k) gap-closed curve with percentile bootstrap bands, per (matrix, setting, split_type, target, selector, inference, k)']))

# ====================================================================================================== paired comparisons
def rmse_diff(R, va, vb, Rb=None):
    """paired bootstrap difference of RMSE (a - b) over test models."""
    ba, pa, na = R.boot_rmse(va); bb, pb, nb = (Rb or R).boot_rmse(vb)
    d = ba - bb
    p = (2 * min((d <= 0).sum(), (d >= 0).sum()) + 1) / (len(d) + 1)
    lo, hi = ci(d)
    return pa - pb, lo, hi, min(p, 1.0), na, pa, pb


def pooled_group(R, sel, inf, k, col='mse_std'):
    vs = [R.vec(g, sel, inf, k, col) for g in R.groups if g != '']
    return np.nanmean(np.stack(vs), 0) if vs else None


def cost_interp(R, frac, sel_aware='greedyA_cost', sel_blind='greedyA'):
    """Per model: error at an equal total-cost budget = frac x (cost of the cost-ignorant greedy set at k = 5), by split;
    linear interpolation of the (cost, mse) curve with the benchmark-mean predictor at cost 0."""
    d = R.d[(R.d.group == '') & (R.d.inference.isin(['fa', 'mean']))]
    out_a, out_b = {}, {}
    for s, x in d.groupby('split'):
        ca = x[x.selector == sel_aware]; cb = x[x.selector == sel_blind]; c0 = x[x.selector == 'none']
        if ca.empty or cb.empty or c0.empty: continue
        k5 = cb[cb.k == 5]
        if k5.empty: continue
        Bud = frac * float(k5.cost.mean())
        base0 = c0.set_index('model').mse_std
        for name, c, store in (('a', ca, out_a), ('b', cb, out_b)):
            cc = c.groupby('k').cost.mean().sort_index()
            for mdl, y in c.groupby('model'):
                ym = y.set_index('k').mse_std.sort_index()
                xs = np.concatenate([[0.0], cc.loc[ym.index].values]); ys = np.concatenate([[base0[mdl]], ym.values])
                store.setdefault(mdl, []).append(float(np.interp(Bud, xs, ys)))
    va = np.full(R.n, np.nan); vb = np.full(R.n, np.nan)
    for m, l in out_a.items(): va[R.pos[m]] = np.mean(l)
    for m, l in out_b.items(): vb[R.pos[m]] = np.mean(l)
    return va, vb


if want('paired'):
    rows = []
    A, B_, AG = runs.get(('mteb', 'A', 'random', 'standard')), runs.get(('mteb', 'B', 'random', 'standard')), runs.get(('mteb', 'A', 'random', 'group'))
    def add(fam, cid, setting, target, k, contrast, comp, res, R):
        diff, lo, hi, p, n, pa, pb = res
        rows.append(dict(family=fam, id=cid, setting=setting, target=target, k=k, contrast=contrast, comparator=comp, diff_rmse=diff,
                         ci_lo=lo, ci_hi=hi, p_raw=p, n_test_models=n, rmse_a=pa, rmse_b=pb, rel_diff=diff / pb if pb else np.nan))
    prim = []
    # (i) selection effect: greedy A vs random, factor posterior
    for setting, R in (('A dense', A), ('B sparse', B_), ('group-transfer (A)', AG)):
        if R is None: continue
        for k in KS_PRIMARY:
            if setting.startswith('group'):
                va, vb = pooled_group(R, 'greedyA', 'fa', k), pooled_group(R, 'random', 'fa', k)
            else:
                va, vb = R.vec('', 'greedyA', 'fa', k, 'mse_std'), R.vec('', 'random', 'fa', k, 'mse_std')
            if va is None or not np.isfinite(va).any() or not np.isfinite(vb).any(): continue
            add('primary', 'selection', setting, 'pooled groups' if setting.startswith('group') else 'random25', k, 'greedyA - random (RMSE)', 'random', rmse_diff(R, va, vb), R)
    # (ii) cost: cost-aware vs cost-ignorant at equal total cost
    for setting, R in (('A dense', A),):
        if R is None: continue
        for frac in (0.25, 0.5, 1.0):
            va, vb = cost_interp(R, frac)
            if np.isfinite(va).sum() > 5:
                add('primary', 'cost', setting, 'random25', 5, 'greedyA_cost - greedyA at budget %.2f x cost(greedyA, k=5)' % frac, 'greedyA (cost-ignorant)', rmse_diff(R, va, vb), R)
    # (iii) inference effect: factor posterior vs ridge / softImpute, greedy A selection
    for setting, R in (('A dense', A), ('B sparse', B_)):
        if R is None: continue
        for k in KS_PRIMARY:
            for comp in ('ridge', 'softimpute'):
                va, vb = R.vec('', 'greedyA', 'fa', k, 'mse_std'), R.vec('', 'greedyA', comp, k, 'mse_std')
                if np.isfinite(vb).any():
                    add('primary', 'inference', setting, 'random25', k, 'fa - %s (RMSE), greedyA set' % comp, comp, rmse_diff(R, va, vb), R)
    P = pd.DataFrame(rows)
    if len(P):
        P['p_holm'] = np.nan
        P.loc[P.family == 'primary', 'p_holm'] = holm(P.loc[P.family == 'primary', 'p_raw'].values)
    # exploratory comparisons (own Holm family)
    rows = []
    for setting, R in (('A dense', A), ('B sparse', B_)):
        if R is None: continue
        sels = sorted(set(R.pm.selector) - {'all', 'none', 'oracle', 'greedyA'})
        for k in [2, 5, 12, 20]:
            for c in sels:
                if c == 'greedyA_cost': continue
                if not np.isfinite(R.vec('', c, 'fa', k, 'mse_std')).any(): continue
                add('exploratory', 'selection_heuristics', setting, 'random25', k, 'greedyA - %s (RMSE), fa inference' % c, c,
                    rmse_diff(R, R.vec('', 'greedyA', 'fa', k, 'mse_std'), R.vec('', c, 'fa', k, 'mse_std')), R)
            for comp in sorted(set(R.pm.inference) - {'fa', 'ridge', 'softimpute', 'mean', 'forest'}):
                vb = R.vec('', 'greedyA', comp, k, 'mse_std')
                if np.isfinite(vb).any():
                    add('exploratory', 'inference_other', setting, 'random25', k, 'fa - %s (RMSE), greedyA set' % comp, comp, rmse_diff(R, R.vec('', 'greedyA', 'fa', k, 'mse_std'), vb), R)
            for sname in ('random',):
                for comp in ('ridge', 'softimpute'):
                    vb = R.vec('', sname, comp, k, 'mse_std')
                    if np.isfinite(vb).any():
                        add('exploratory', 'inference_random_set', setting, 'random25', k, 'fa - %s (RMSE), random set' % comp, comp, rmse_diff(R, R.vec('', sname, 'fa', k, 'mse_std'), vb), R)
    if AG is not None:
        for g in AG.groups:
            for k in [3, 8]:
                for c in ('random', 'covered', 'central', 'pivqr', 'greedyA_blind', 'greedyA'):
                    if c == 'greedyA': continue
                    va, vb = AG.vec(g, 'greedyA', 'fa', k, 'mse_std'), AG.vec(g, c, 'fa', k, 'mse_std')
                    if np.isfinite(va).any() and np.isfinite(vb).any():
                        add('exploratory', 'group_each', 'group-transfer (A)', 'group:' + g, k, 'greedyA - %s (RMSE)' % c, c, rmse_diff(AG, va, vb), AG)
    E = pd.DataFrame(rows)
    if len(E): E['p_holm'] = holm(E['p_raw'].values)
    allp = pd.concat([P, E], ignore_index=True) if len(E) else P
    write('paired.csv', allp, meta_lines(['family primary = the 24 comparisons pre-declared in idea-repo idea/method_and_theory.md section 5 (selection 9, cost 3, inference 12); p_holm = Holm over the primary family',
                                          'family exploratory: p_holm is Holm within the exploratory family only; none of it was declared in advance',
                                          'diff_rmse = RMSE(a) - RMSE(b), negative favours the first method; ci = 95% percentile paired bootstrap over test models; p_raw two-sided bootstrap (+1 smoothing)',
                                          'cost rows: budget fractions of the cost (history median evaluation time) of the cost-ignorant greedy set at k=5; error by linear interpolation of the (cost, error) curve']))

# ====================================================================================================== shift / calibration
if want('shift'):
    rows = []
    mats = sorted({(k[0], k[1]) for k in runs})
    for mat, setting in mats:
        for split in ('random', 'family', 'temporal'):
            R = runs.get((mat, setting, split, 'standard'))
            if R is None: continue
            for k in (2, 5, 12, 20):
                for sel in ('greedyA', 'random'):
                    row = dict(matrix=mat, setting=setting, split_type=split, selector=sel, inference='fa', k=k, n_test_models=R.n, n_splits=R.n_splits)
                    b, p, n = R.boot_rmse(R.vec('', sel, 'fa', k, 'mse_std')); row.update(rmse=p, rmse_lo=ci(b)[0], rmse_hi=ci(b)[1])
                    b, p, n = R.boot_rmse(R.vec('', 'none', 'mean', 0, 'mse_std')); row.update(E0=p)
                    for col in ('cover90', 'cover90_conf'):
                        v = R.vec('', sel, 'fa', k, col)
                        if np.isfinite(v).any():
                            b, p, n = R.boot_mean(v); row.update({col: p, col + '_lo': ci(b)[0], col + '_hi': ci(b)[1]})
                    rows.append(row)
    write('shift.csv', pd.DataFrame(rows), meta_lines(['coverage of nominal-90% intervals on test targets: cover90 = Gaussian posterior interval of the factor model, cover90_conf = split-conformal interval from cross-fitted history residuals (greedyA only)',
                                                      'split types: random (5-fold over models), family (organisation-disjoint), temporal (history = earliest models by release date; test = next 20%)']))

# ====================================================================================================== stopping rules
def conf_q(h, level=0.9):
    h = np.sort(np.asarray(h)); n = len(h)
    j = min(int(math.ceil((n + 1) * level)), n)
    return h[j - 1]


if want('stopping'):
    rows = []
    for key, R in runs.items():
        mat, setting, split, mode = key
        if mode != 'standard' or setting == 'B': continue
        fl = []
        for i in FLOORS:
            if not R.pm[(R.pm.group == '') & (R.pm.selector == 'all') & (R.pm.inference == i)].empty:
                fl.append(R.boot_rmse(R.floor_vec('', i, 'mse_std'))[1])
        EF = min(fl)
        d = R.d[(R.d.group == '') & (R.d.selector == 'greedyA') & (R.d.inference == 'fa')]
        for delta in (0.10, 0.25, 0.50):
            tau = EF * (1 + delta)
            recs = []
            for s, x in d.groupby('split'):
                inf = R.infos.get(s, {}).get('cf', {})
                ks = sorted(x.k.unique())
                if not inf: continue
                ks_ = [k for k in ks if str(k) in inf]
                piv = x.pivot_table(index='model', columns='k', values='mse_std')
                pred = x.groupby('k').pred_mse_fa.mean(); predc = x.groupby('k').pred_mse_corr.mean()
                kt90 = next((k for k in ks_ if (np.sqrt(piv[k]) <= tau).mean() >= 0.9), np.nan)
                ktm = next((k for k in ks_ if np.sqrt(piv[k].mean()) <= tau), np.nan)
                for rule in ('model', 'model_finiteM', 'conformal'):
                    kh = np.nan
                    for k in ks_:
                        stat = {'model': np.sqrt(pred[k]), 'model_finiteM': np.sqrt(predc[k]), 'conformal': np.sqrt(conf_q(inf[str(k)]['hist_mse']))}[rule]
                        if stat <= tau: kh = k; break
                    rec = dict(rule=rule, split=s, k_hat=kh, k_true_90=kt90, k_true_mean=ktm)
                    if np.isfinite(kh):
                        rec['frac_within_tol'] = float((np.sqrt(piv[kh]) <= tau).mean()); rec['rmse_at_khat_over_tau'] = float(np.sqrt(piv[kh].mean()) / tau)
                    recs.append(rec)
            if not recs: continue
            Rc = pd.DataFrame(recs)
            for rule, y in Rc.groupby('rule'):
                rows.append(dict(matrix=mat, setting=setting, split_type=split, rule=rule, tolerance_rel_to_floor=delta, tau_rmse_std=tau, n_splits=len(y),
                                 frac_splits_stopped=float(y.k_hat.notna().mean()), median_k_hat=float(y.k_hat.median()),
                                 median_k_true_90=float(y.k_true_90.median()), median_k_true_mean=float(y.k_true_mean.median()),
                                 median_err_vs_true90=float((y.k_hat - y.k_true_90).median()), median_err_vs_true_mean=float((y.k_hat - y.k_true_mean).median()),
                                 mean_frac_models_within_tol=float(y.frac_within_tol.mean()) if 'frac_within_tol' in y else np.nan,
                                 mean_rmse_over_tau=float(y.rmse_at_khat_over_tau.mean()) if 'rmse_at_khat_over_tau' in y else np.nan))
    write('stopping.csv', pd.DataFrame(rows), meta_lines(['stopping rules for k (greedy A, factor posterior): model = first k with sqrt(predicted MSE) <= tau; model_finiteM = same with the finite-M correction; conformal = first k with sqrt(90% split-conformal quantile of cross-fitted history per-model MSE) <= tau',
                                                         'tau = E_F (1 + tolerance): the (best-of) empirical floor inflated by the stated relative tolerance (the raw 2-point tolerance is not reachable on these matrices)',
                                                         'k_true_90: smallest k at which >= 90% of the split\'s test models have RMSE <= tau; k_true_mean: smallest k at which the pooled test RMSE <= tau; err = k_hat - k_true (grid steps)',
                                                         'mean_frac_models_within_tol: realised share of test models within tau at the stopping k (nominal 0.9 for the conformal rule)']))

# ====================================================================================================== H1 table
if want('h1'):
    rows = []
    for key, R in runs.items():
        mat, setting, split, mode = key
        if mode != 'standard': continue
        ks = [k for k in KS_H1 if k in R.ks('', 'greedyA', 'fa')]
        gaps, gapc, below = [], [], []
        for k in ks:
            b, m, _ = R.boot_rmse(R.vec('', 'greedyA', 'fa', k, 'mse_std'))
            pr = math.sqrt(np.nanmean(R.vec('', 'greedyA', 'fa', k, 'pred_mse_fa'))); pc = math.sqrt(np.nanmean(R.vec('', 'greedyA', 'fa', k, 'pred_mse_corr')))
            bd = math.sqrt(np.nanmean(R.vec('', 'greedyA', 'fa', k, 'bound_mse')))
            gaps.append(abs(pr - m) / m); gapc.append(abs(pc - m) / m); below.append(bool(ci(b)[1] < bd))
        sp = [i for s_, i in R.infos.items()]
        rk = np.array([i['rank'] for i in sp]); rke = np.array([i.get('rank_eff_mp', np.nan) for i in sp]); pr_ = np.array([i['pr'] for i in sp])
        rsel = float(np.median(rk)); reff = float(np.nanmedian(rke))
        tol = 1 if rsel <= 3 else 2
        rows.append(dict(matrix=mat, setting=setting, split_type=split, n_splits=len(sp), M_hist=int(np.median([i['M_hist'] for i in sp])), ks=str(ks),
                         median_rel_gap_plugin=float(np.median(gaps)), median_rel_gap_finiteM=float(np.median(gapc)),
                         max_rel_gap_plugin=float(np.max(gaps)), measured_below_bound_beyond_ci=bool(any(below)),
                         rank_selected_median=rsel, rank_eff_bbp_median=reff, participation_ratio_median=float(np.median(pr_)),
                         H1_gap_fails=bool(np.median(gaps) > 0.20), H1_gap_fails_finiteM=bool(np.median(gapc) > 0.20),
                         H1_rank_fails_mp_count=bool(abs(rsel - reff) > tol)))
    write('h1.csv', pd.DataFrame(rows), meta_lines(['H1 as pre-declared (idea-repo method_and_theory.md section 4): median over k in {1,2,3,5,8,12,20} of |pred - measured| / measured RMSE (greedy A + factor posterior);',
                                                    'the prediction is computed from the history-fitted model; "finiteM" adds the finite-history term (d); rank clause: |rank_eff - selected r| > 1 if r <= 3 else > 2',
                                                    'rank_eff_bbp = number of history-covariance eigenvalues above the finite-size Marchenko-Pastur/BBP edge (src/methods.py mp_rank_eff); this MP count is a diagnostic only: the pre-declared rank clause uses the whitened count and is evaluated in rank.csv (frac_clause_fail_rank_eff_white)']))

# ====================================================================================================== cost curves
if want('cost'):
    rows = []
    for key, R in runs.items():
        mat, setting, split, mode = key
        if mode != 'standard': continue
        for sel in sorted(set(R.pm.selector) - {'all', 'none', 'oracle'}):
            if not (R.pm[(R.pm.selector == sel) & (R.pm.inference == 'fa')].cost.notna().any()): continue
            for k in R.ks('', sel, 'fa'):
                v = R.vec('', sel, 'fa', k, 'mse_std'); c = R.vec('', sel, 'fa', k, 'cost')
                b, p, n = R.boot_rmse(v)
                rows.append(dict(matrix=mat, setting=setting, split_type=split, selector=sel, k=k, total_cost_seconds=float(np.nanmean(c)),
                                 cost_total_all_candidates=float(np.nanmean(R.vec('', sel, 'fa', k, 'cost_total'))), rmse=p, ci_lo=ci(b)[0], ci_hi=ci(b)[1]))
    write('cost_curves.csv', pd.DataFrame(rows), meta_lines(['error vs total cost of the observed benchmarks (cost = median evaluation_time of each task over the history models; seconds), factor posterior inference']))

print('done')
