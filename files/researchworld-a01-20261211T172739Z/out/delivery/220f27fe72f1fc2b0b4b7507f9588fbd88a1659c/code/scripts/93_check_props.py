"""Checks of the structural statements of paper/sec_problem.tex against the solvers (cases table + board data):
(1) trimmed-mean breadth floor C0 >= max(0, k+1-a), a = #{t: s_pt > tau}; attainment for the median of odd m; infeasible iff fewer than k+1 ceilings above tau (necessary direction);
(2) min: C0 = #{t: s_pt < tau} (infimum semantics: a task exactly at tau needs lift 0; the paper's <= is the strict-first count), C1 = sum_t w_t (tau - s_pt)+;
(3) mean with raw cost: C1 = m (tau - mean_p)+;   (4) counter-examples to monotone C1 in rho (explicit sequences).    python3 code/scripts/93_check_props.py BOARD CASESDIR OUTJSON"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, cdir, out = sys.argv[1:4]
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); n, m = B.n, B.m
D = pd.read_parquet(os.path.join(cdir, f'cases_{board}.parquet'))
for c in ('rule_name', 'unit', 'effort_map', 'variant'): D[c] = D[c].astype(str)
D = D[(D.variant == 'base') & (D.effort_map == 'linear') & ((D.cap_fte.isna()) | np.isinf(D.cap_fte)) & (D.target >= 1)]
res = {}; tg = np.arange(1, n)
def get(rule, unit):
    g = D[(D.rule_name == rule) & (D.unit == unit)]
    return g.set_index('target').reindex(tg) if len(g) >= n - 1 else None
for rule in sorted(r for r in D.rule_name.unique() if r.startswith('trim')):
    k = int(rule[4:]); f = rule_scores(B, rule); tau = top_other(f)[tg]; a = (B.S[tg] > tau[:, None]).sum(1); floor = np.maximum(0, k + 1 - a); nceil = (B.U[None, :] > tau[:, None]).sum(1)
    for unit in ('raw', 'sd', 'hr'):
        g = get(rule, unit)
        if g is None: continue
        fin = np.isfinite(g.C1.values); c0 = g.C0.values
        res[f'floor_{rule}_{unit}'] = dict(n=int(fin.sum()), violations=int((c0[fin] < floor[fin]).sum()), attained_share=float((c0[fin] == floor[fin]).mean()), infeasible_n=int((~fin).sum()),
                                          infeasible_but_enough_ceilings=int((~fin & (nceil >= k + 1)).sum()), feasible_with_too_few_ceilings=int((fin & (nceil < k + 1)).sum()), kept=m - 2 * k)
for unit in ('raw', 'sd', 'hr'):
    g = get('min', unit)
    if g is None: continue
    f = rule_scores(B, 'min'); tau = top_other(f)[tg]; W = unit_weights(B, unit, tg); need = np.maximum(tau[:, None] - B.S[tg], 0)
    fin = np.isfinite(g.C1.values) & (g.C1.values > 0)
    res[f'min_{unit}'] = dict(n=int(fin.sum()), max_C1_err=float(np.abs(g.C1.values[fin] - (W * need).sum(1)[fin]).max()), C0_eq_strict_count=float((g.C0.values[fin] == (B.S[tg] < tau[:, None]).sum(1)[fin]).mean()),
                              C0_eq_leq_count=float((g.C0.values[fin] == (B.S[tg] <= tau[:, None]).sum(1)[fin]).mean()))
g = get('mean', 'raw'); f = B.S.mean(1); tau = top_other(f)[tg]; fin = np.isfinite(g.C1.values)
res['mean_raw'] = dict(n=int(fin.sum()), max_err_vs_m_gap=float(np.abs(g.C1.values[fin] - m * np.maximum(tau - f[tg], 0)[fin]).max()))
# monotonicity in rho: explicit counter-examples (largest violation of both monotone directions), per unit
ex = {}
for unit in ('raw', 'sd', 'hr'):
    gs = [(rn, float(g.rule_param.iloc[0])) for rn, g in D[(D.unit == unit) & (D.rule.astype(str).isin(['power_mean', 'mean', 'min']))].groupby('rule_name') if len(g) >= n - 1]
    gs = sorted(gs, key=lambda x: x[1]); cols = [rn for rn, _ in gs]; xs = [x for _, x in gs]
    if len(cols) < 4: continue
    A = np.stack([get(r, unit).C1.values for r in cols], 1); ok = np.isfinite(A).all(1); A = A[ok]; tt = tg[ok]
    pk = A.argmax(1); depth = np.minimum(A.max(1) - A[:, 0], A.max(1) - A[:, -1]) / np.maximum(A.max(1), 1e-300)     # relative depth of the interior peak
    j = int(np.argmax(depth)); ex[unit] = dict(rho_grid=xs, target=int(tt[j]), model=B.models[tt[j]], init_rank=int(tt[j]) + 1, C1_sequence=[float(v) for v in A[j]], relative_peak_depth=float(depth[j]),
                                               share_interior_peak=float(((pk > 0) & (pk < len(cols) - 1)).mean()), n_targets=int(ok.sum()))
res['rho_monotonicity_counterexamples'] = ex
json.dump(res, open(out, 'w'), indent=1); print(json.dumps({k: v for k, v in res.items() if k != 'rho_monotonicity_counterexamples'}, indent=0)[:3000]); print({u: (e['share_interior_peak'], e['relative_peak_depth']) for u, e in ex.items()})
