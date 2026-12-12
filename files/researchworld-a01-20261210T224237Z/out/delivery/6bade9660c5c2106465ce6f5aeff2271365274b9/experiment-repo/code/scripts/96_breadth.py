"""Breadth-limited cost C_f^(k)(p) (at most k tasks touched; inf if infeasible) and minimum breadth B_f(p) = least k with finite C^(k).
OLL (m=6): exact by enumeration of the 63 task subsets (zero effort cap outside the subset), on the stratified 541-target set, rules mean, min, pm-1, pm0, trim1, trim2.
HELM (m=57): mean and meanz by a cardinality-constrained MILP (sum z <= k) on a k grid; min and median (trim28) in closed form (B_min = #{s_t < tau}, B_median = max(0, 29 - #{s_t >= tau}), C^(k) = C for k >= B).
Output long parquet: board, target, model, rule, unit, k, C_k, B_f, C1 (unrestricted), C0 (unrestricted).
python3 code/scripts/96_breadth.py BOARD OUT.parquet RULES(comma) UNITS(comma)"""
import sys, os, itertools, time, numpy as np, pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from targets import oll_targets
board, out, rules, units = sys.argv[1], sys.argv[2], sys.argv[3].split(','), sys.argv[4].split(',')
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); m = B.m
tg = oll_targets(B.n) if board == 'oll' else np.arange(1, B.n)
tg = tg[tg >= 1]; rows = []
def card_milp(w, a, cap, G, k):       # min w.d  s.t. a.d >= G, 0<=d<=cap z, sum z <= k, z binary
    nv = 2 * m; c = np.concatenate([w, np.zeros(m)])
    A = [np.concatenate([a, np.zeros(m)])]; lb = [G]; ub = [np.inf]
    for t in range(m):
        r = np.zeros(nv); r[t] = 1; r[m + t] = -cap[t]; A.append(r); lb.append(-np.inf); ub.append(0.0)
    r = np.zeros(nv); r[m:] = 1; A.append(r); lb.append(0); ub.append(k)
    res = milp(c, constraints=LinearConstraint(np.array(A), lb, ub), integrality=np.concatenate([np.zeros(m), np.ones(m)]), bounds=Bounds(np.zeros(nv), np.concatenate([cap, np.ones(m)])), options=dict(time_limit=20, mip_rel_gap=1e-9))
    return res.fun if res.status in (0, 1) and res.x is not None else np.inf
for unit in units:
    for rule in rules:
        t0 = time.time(); C, D = solve_score_rule(B, rule, tg, unit); f = rule_scores(B, rule); tau = top_other(f)[tg]; s0 = B.S[tg]; W = unit_weights(B, unit, tg); head = B.U[None] - s0
        if board == 'oll':
            ks = list(range(1, m + 1)); best = np.full((len(tg), m + 1), np.inf)       # best[:, s] = min cost over subsets of exactly s tasks
            for s in range(1, m + 1):
                for sub in itertools.combinations(range(m), s):
                    cap = np.zeros((len(tg), m)); cap[:, list(sub)] = np.inf
                    c, _ = solve_score_rule(B, rule, tg, unit, cap=cap); best[:, s] = np.minimum(best[:, s], c)
            Ck = np.minimum.accumulate(best[:, 1:], axis=1)
        else:
            ks = [1, 2, 3, 4, 5, 8, 12, 20, 30, 45, 57]; Ck = np.full((len(tg), len(ks)), np.inf); Bexact = np.full(len(tg), np.nan)
            for i, t in enumerate(tg):
                if not np.isfinite(C[i]): continue
                if C[i] == 0: Ck[i] = 0; continue
                if rule == 'min': Bf = int((s0[i] < tau[i] - 1e-12).sum())
                elif rule == f'trim{(m - 1) // 2}': Bf = max(0, (m + 1) // 2 - int((s0[i] >= tau[i] - 1e-12).sum()))
                elif rule in ('mean', 'meanz'):      # least number of tasks whose headroom covers the required gain (sorted cover)
                    a = np.ones(m) if rule == 'mean' else 1.0 / B.sigma; cs = np.cumsum(np.sort(a * head[i])[::-1]); Bf = int(np.searchsorted(cs, m * (tau[i] - f[tg[i]]) - 1e-12) + 1)
                else: Bf = None
                Bexact[i] = Bf if Bf is not None else np.nan
                for j, k in enumerate(ks):
                    if rule in ('min', f'trim{(m - 1) // 2}'): Ck[i, j] = C[i] if k >= Bf else np.inf
                    elif rule in ('mean', 'meanz'):
                        a = np.ones(m) if rule == 'mean' else 1.0 / B.sigma
                        Ck[i, j] = card_milp(W[i], a, head[i], m * (tau[i] - f[tg[i]]), k)
                    else: Ck[i, j] = np.nan
        Bgrid = np.array([next((ks[j] for j in range(len(ks)) if np.isfinite(Ck[i, j])), np.nan) for i in range(len(tg))])
        Bf = np.where(C == 0, 0, Bexact if board == 'helm' else Bgrid)
        nz = (np.nan_to_num(D, nan=0.0) > 1e-9).sum(1)
        for j, k in enumerate(ks):
            rows.append(pd.DataFrame(dict(board=board, target=tg, model=[B.models[t] for t in tg], rule=rule, unit=unit, k=k, C_k=Ck[:, j], B_f=Bf, C1=C, C0=np.where(np.isfinite(C), nz, np.nan))))
        print(board, unit, rule, round(time.time() - t0, 1), 's', flush=True)
        pd.concat(rows, ignore_index=True).to_parquet(out, index=False, compression='zstd')
print('HUTIAN_WAKE: breadth done', board, rules, units)
