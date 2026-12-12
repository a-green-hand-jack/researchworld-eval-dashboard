"""Validation of the trimmed-mean MILP (solve_trimmed_milp).
(a) Open LLM (m=6): exact enumeration reference.  trimmed mean >= tau  <=>  exists a set L of k tasks (dropped from below) such that every j-subset of the other m-k tasks has sum >= j*tau (j = m-2k);
    for each L this is an LP; the minimum over L is the exact cost.  Compared with the solver on a random sample of targets, units raw/sd/hr.
(b) HELM (m=57): MILP status, relative gap and time-limit hits of the production setting (time_limit 20 s) on a sample of targets, and the cost change when re-solved with time_limit 200 s.
python3 code/scripts/31_trim_check.py OUT.json"""
import sys, os, json, itertools, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from scipy.optimize import linprog
from boards import *; from pipeline import *; from targets import oll_targets
out = {}; rng = np.random.default_rng(5)
def exact_trim(s, tau, k, w, cap):
    m = len(s); j = m - 2 * k; best = np.inf
    for L in itertools.combinations(range(m), k):
        rest = [t for t in range(m) if t not in L]; A = []; b = []
        for sub in itertools.combinations(rest, j):
            r = np.zeros(m); r[list(sub)] = -1; A.append(r); b.append(sum(s[t] for t in sub) - j * tau)       # -sum d <= sum s - j tau
        res = linprog(w, A_ub=np.array(A), b_ub=-(-np.array(b)) * 0 + np.array(b), bounds=[(0, c) for c in cap], method='highs')
        if res.status == 0: best = min(best, res.fun)
    return best
O = load_oll(DATA + '/openllm/contents.parquet'); tg = np.sort(rng.choice(oll_targets(O.n), 120, replace=False)); tg = tg[tg >= 1]
for rule in ('trim1', 'trim2'):
    k = int(rule[4:]); f = rule_scores(O, rule); tau = top_other(f)[tg]
    for unit in ('raw', 'sd', 'hr'):
        c, d = solve_score_rule(O, rule, tg, unit); W = unit_weights(O, unit, tg); cap = O.U[None] - O.S[tg]; worst = 0.0; nb = 0
        for i, t in enumerate(tg):
            if c[i] == 0: continue
            e = exact_trim(O.S[t], tau[i], k, W[i], cap[i]); worst = max(worst, abs(e - c[i]) / max(abs(e), 1e-9)); nb += 1
        out[f'oll_{rule}_{unit}'] = dict(cases=nb, max_rel_diff=worst); print(rule, unit, nb, worst, flush=True)
H = load_helm_board(DATA + '/helm/v1.13.0'); ht = np.sort(rng.choice(np.arange(1, H.n), 12, replace=False))
for k in (5, 14, 20):
    rule = f'trim{k}'; f = rule_scores(H, rule); tau = top_other(f)[ht]; s0 = H.S[ht]; cap = H.U[None] - s0
    for unit in ('raw', 'hr'):
        W = unit_weights(H, unit, ht); lg1 = []; lg2 = []
        c1, _ = solve_trimmed_milp(s0, tau, k, W, cap, time_limit=20, log=lg1); c2, _ = solve_trimmed_milp(s0, tau, k, W, cap, time_limit=200, log=lg2)
        st = [x[1] for x in lg1]; gaps = [x[2] for x in lg1 if x[2] is not None]
        ok = np.isfinite(c1) & np.isfinite(c2) & (c2 > 0)
        out[f'helm_{rule}_{unit}'] = dict(cases=int(len(lg1)), status_counts={str(u): int(sum(1 for x in st if x == u)) for u in set(st)}, max_gap_20s=float(max(gaps)) if gaps else None, max_rel_cost_change_200s=float(np.max(np.abs(c1[ok] - c2[ok]) / c2[ok])) if ok.any() else None,
                                                  worst_status_200s=int(max(x[1] for x in lg2)))
        print(rule, unit, out[f'helm_{rule}_{unit}'], flush=True)
json.dump(out, open(sys.argv[1], 'w'), indent=1); print('HUTIAN_WAKE: trim check done')
