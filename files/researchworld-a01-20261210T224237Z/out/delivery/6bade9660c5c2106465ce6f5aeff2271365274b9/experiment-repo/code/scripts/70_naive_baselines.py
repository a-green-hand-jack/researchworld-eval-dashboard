"""C7: naive predictors vs the exact optimum (score rules, Open LLM and HELM, all targets ranked 2+).
 uniform spread: same increment on every task (capped at headroom), scaled to the least that makes the target first;
 random allocation: Dirichlet(1) direction, same scaling, mean of 20 draws;  single task: best single task (inf if none reaches);
 aggregate gap: tau - f(p) as a predictor of the optimal cost (Spearman / log-log R^2) and of the rank rules' costs (Borda points gap).
python3 code/scripts/70_naive_baselines.py BOARD RESDIR OUTFILE.csv"""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from rankrules import borda_scores; from scipy.stats import spearmanr
board, res, out = sys.argv[1:4]; rng = np.random.default_rng(0)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); n, m = B.n, B.m
Z = {}
for fz in glob.glob(os.path.join(res, f'score_{board}*.npz')): z = np.load(fz); Z.update({k: z[k] for k in z.files if k.endswith('|cost')})
def fval(rule, X):
    if rule == 'mean': return X.mean(-1)
    if rule == 'min': return X.min(-1)
    if rule == 'meanz': return ((X - B.S.mean(0)) / B.sigma).mean(-1)
    if rule.startswith('pm'): return power_mean(X, float(rule[2:]))
    return trimmed_mean(X, int(rule[4:]))
def scaled_cost(rule, s0, tau, w, cap, D):
    """least lam with f(s0 + min(lam*D, cap)) >= tau, per target; cost = sum w*delta.  D: (T, m) nonneg directions."""
    T = len(s0); lo = np.zeros(T); hi = np.ones(T)
    ok_top = fval(rule, s0 + cap) >= tau - 1e-12
    for _ in range(60):                                  # grow the bracket until reached (or cap-saturated)
        reach = fval(rule, s0 + np.minimum(hi[:, None] * D, cap)) >= tau - 1e-12
        if reach.all(): break
        hi = np.where(reach, hi, hi * 4)
    for _ in range(60):
        mid = (lo + hi) / 2; reach = fval(rule, s0 + np.minimum(mid[:, None] * D, cap)) >= tau - 1e-12
        hi = np.where(reach, mid, hi); lo = np.where(reach, lo, mid)
    d = np.minimum(hi[:, None] * D, cap); reach = fval(rule, s0 + d) >= tau - 1e-9
    return np.where(reach, (w * d).sum(1), np.inf)
rows = []; rules = ['mean', 'min', 'pm0', 'pm-1', 'trim1' if board == 'oll' else 'trim28', 'trim2' if board == 'oll' else 'trim14']
t = np.arange(1, n); s0 = B.S[t]; cap = B.U[None] - s0
for rule in rules:
    f = fval(rule, B.S); tau = top_other(f)[t]; gap = tau - f[t]
    for unit in ('raw', 'sd', 'hr'):
        w = unit_weights(B, unit, t); opt = Z[f'{rule}|{unit}|cost'][t]; ok = np.isfinite(opt) & (opt > 0)
        uni = scaled_cost(rule, s0, tau, w, cap, np.ones_like(s0))
        rnd = np.mean([scaled_cost(rule, s0, tau, w, cap, rng.dirichlet(np.ones(m), len(t))) for _ in range(20)], axis=0)
        single = np.full(len(t), np.inf)
        for j in range(m):
            D = np.zeros_like(s0); D[:, j] = 1; single = np.minimum(single, scaled_cost(rule, s0, tau, w, cap, D))
        r = dict(board=board, rule=rule, unit=unit, n=int(ok.sum()),
                 spearman_gap_cost=spearmanr(gap[ok], opt[ok])[0], r2_loglog_gap_cost=float(np.corrcoef(np.log(gap[ok]), np.log(opt[ok]))[0, 1] ** 2),
                 spearman_rank_cost=spearmanr(t[ok], opt[ok])[0])
        for nm, v in (('uniform', uni), ('random', rnd), ('single', single)):
            fin = ok & np.isfinite(v); rr = v[fin] / opt[fin]
            r[f'{nm}_median_ratio'] = float(np.median(rr)) if fin.any() else np.nan; r[f'{nm}_feasible'] = float(fin.sum() / ok.sum()); r[f'{nm}_min_ratio'] = float(rr.min()) if fin.any() else np.nan
        rows.append(r); print(rule, unit, {k: round(v, 3) if isinstance(v, float) else v for k, v in r.items() if 'median' in k or 'spearman' in k}, flush=True)
# rank rules: Borda points gap vs exact cost
bs = borda_scores(B.S); gb = (bs.max() - bs)[t]
for fn in sorted(glob.glob(os.path.join(res, f'rank_{board}_*.jsonl'))): pass
rc = {}
for fn in sorted(glob.glob(os.path.join(res, f'rank_{board}_*.jsonl'))):
    for q in map(json.loads, open(fn)):
        if q['rule'] == 'borda' and q['cost'] is not None and q['target'] > 0: rc[(q['unit'], q['target'])] = q['cost']
for unit in ('raw', 'sd', 'hr'):
    ks = [k for k in rc if k[0] == unit]; ti = np.array([k[1] for k in ks]); cc = np.array([rc[k] for k in ks]); ok = cc > 0
    rows.append(dict(board=board, rule='borda', unit=unit, n=int(ok.sum()), spearman_gap_cost=spearmanr(gb[ti[ok] - 1], cc[ok])[0],
                     r2_loglog_gap_cost=float(np.corrcoef(np.log(np.maximum(gb[ti[ok] - 1], .5)), np.log(cc[ok]))[0, 1] ** 2), spearman_rank_cost=spearmanr(ti[ok], cc[ok])[0]))
pd.DataFrame(rows).to_csv(out, index=False); print('done')
