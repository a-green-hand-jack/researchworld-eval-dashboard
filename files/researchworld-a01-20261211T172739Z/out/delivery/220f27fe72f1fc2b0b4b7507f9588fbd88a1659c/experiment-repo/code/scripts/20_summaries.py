"""Summaries of cost-to-first (C2/C3/C4): paired ratios vs the board mean with bootstrap CIs, breadth, cost vs initial rank.
python3 code/scripts/20_summaries.py BOARD RESDIR OUTDIR   (RESDIR holds score_<board>.npz, rank_*.jsonl, copeland_*.jsonl)"""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from targets import OLL_STRATA
board, res, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
n, m = B.n, B.m; TOL = 1e-9
cost, breadth = {}, {}          # (rule, unit) -> array over all n targets (nan = not computed)
for fz in sorted(glob.glob(os.path.join(res, f'score_{board}*.npz'))):
    z = np.load(fz)
    for k in z.files:
        p = k.split('|')
        if len(p) == 3 and p[2] == 'cost':
            cost[(p[0], p[1])] = z[k].astype(float); breadth[(p[0], p[1])] = (z[f'{p[0]}|{p[1]}|delta'] > TOL).sum(1).astype(float)
for fn in sorted(glob.glob(os.path.join(res, f'rank_{board}_*.jsonl')) + glob.glob(os.path.join(res, f'copeland_{board}_*.jsonl'))):
    for r in map(json.loads, open(fn)):
        key = (r['rule'], r['unit'])
        if key not in cost: cost[key] = np.full(n, np.nan); breadth[key] = np.full(n, np.nan)
        cost[key][r['target']] = np.inf if r['cost'] is None else r['cost']
        breadth[key][r['target']] = sum(1 for x in r['delta'] if x is not None and x > TOL)
rank = np.arange(1, n + 1)      # boards are sorted by the board rule: index = initial rank (ties broken by order)
rng = np.random.default_rng(0); NB = 2000
strata = [(lo, hi) for lo, hi, _ in OLL_STRATA] if board == 'oll' else [(1, 1), (2, 5), (6, 20), (21, 79)]

def strat_of(rk):
    return np.array([next((j for j, (lo, hi) in enumerate(strata) if lo <= r <= hi), -1) for r in rk])
sid = strat_of(rank)
# 'stratified' set = targets of the rank rules (Open LLM: the fixed stratified sample; HELM: all models); weights N_s/n_s restore the board population
def wgm_ci(r, w, grp):
    """weighted geometric mean of r (weights w), bootstrap CI resampling targets within strata (grp)"""
    ok = np.isfinite(r) & (r > 0); r, w, grp = r[ok], w[ok], grp[ok]
    if len(r) < 3: return (np.nan,) * 3 + (len(r),)
    l = np.log(r); est = np.exp((w * l).sum() / w.sum()); idx = [np.where(grp == g)[0] for g in np.unique(grp)]; bs = []
    for _ in range(NB):
        ii = np.concatenate([rng.choice(ix, len(ix)) for ix in idx]); bs.append((w[ii] * l[ii]).sum() / w[ii].sum())
    return est, np.exp(np.percentile(bs, 2.5)), np.exp(np.percentile(bs, 97.5)), len(r)

def wmedian(x, w):
    o = np.argsort(x); cw = np.cumsum(w[o]); return float(x[o][np.searchsorted(cw, 0.5 * cw[-1])])

ref = ('borda', 'raw')
strat_set = np.isfinite(cost[ref]) & (rank > 1) if ref in cost else np.zeros(n, bool)
Ns = np.array([min(hi, n) - lo + 1 for lo, hi in strata])
rows = []
for (rule, unit), c in sorted(cost.items()):
    base = cost.get(('mean', unit))
    for setname, tset in (('census', np.ones(n, bool)), ('stratified', strat_set)):
        if setname == 'census' and np.isnan(c).any(): continue
        for lab, (lo, hi) in [('all', (2, n))] + [(f'{a}-{b}', (a, b)) for a, b in strata if a > 1]:
            sel = tset & (rank >= lo) & (rank <= hi) & np.isfinite(c) & np.isfinite(base) & (base > 0)
            if sel.sum() == 0: continue
            cnt = np.bincount(sid[sel], minlength=len(strata)); w = (Ns / np.maximum(cnt, 1))[sid[sel]]
            g, l, h, k = wgm_ci(c[sel] / base[sel], w, sid[sel]); rr = c[sel] / base[sel]
            cheaper = float((w * ((rr < 1 - 1e-9) + 0.5 * (np.abs(rr - 1) <= 1e-9))).sum() / w.sum())
            bk = breadth[(rule, unit)][sel]
            rows.append(dict(board=board, set=setname, rule=rule, unit=unit, stratum=lab, n=int(sel.sum()), ratio_gm=g, ci_lo=l, ci_hi=h, share_cheaper=cheaper,
                             median_cost=wmedian(c[sel], w), median_cost_mean=wmedian(base[sel], w),
                             median_breadth=wmedian(bk, w), frac_full_breadth=float((w * (bk >= m)).sum() / w.sum())))
pd.DataFrame(rows).to_csv(os.path.join(out, f'ratios_{board}.csv'), index=False)

rows = []   # cost vs initial rank (Spearman and per-stratum medians)
from scipy.stats import spearmanr
for (rule, unit), c in sorted(cost.items()):
    ok = np.isfinite(c) & (rank > 1)
    if ok.sum() > 5: rows.append(dict(board=board, rule=rule, unit=unit, n=int(ok.sum()), spearman_cost_vs_rank=spearmanr(rank[ok], c[ok])[0]))
pd.DataFrame(rows).to_csv(os.path.join(out, f'rank_corr_{board}.csv'), index=False)

rows = []   # per-case set
for (rule, unit), c in sorted(cost.items()):
    for t in np.where(np.isfinite(c) | np.isinf(c))[0]:
        rows.append((rule, unit, int(t), int(rank[t]), float(c[t]), float(breadth[(rule, unit)][t])))
pd.DataFrame(rows, columns=['rule', 'unit', 'target', 'init_rank', 'cost', 'breadth']).to_csv(os.path.join(out, f'cases_{board}.csv.gz'), index=False)
print('summaries written for', board, len(cost), 'rule/unit combos')
