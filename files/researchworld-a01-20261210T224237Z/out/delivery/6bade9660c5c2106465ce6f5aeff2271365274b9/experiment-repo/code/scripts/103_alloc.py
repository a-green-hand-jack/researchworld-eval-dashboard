"""the allocation at the optimum and the binding rival, for score rules, on the top contenders (board index 1..10 = initial ranks 2..11) and a few lower targets.
Long table: one row per (board, target, rule, unit, task): gain d_t (board units), effort w_t d_t (unit), initial score, threshold tau, binding rival (index and name), C1, top-task share.
python3 code/scripts/103_alloc.py BOARD OUT.parquet"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, out = sys.argv[1:3]
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); n, m = B.n, B.m
tg = np.array(list(range(1, 11)) + ([50, 200, 1000] if board == 'oll' else [20, 40]))
med = f'trim{(m - 1) // 2}'
rules = ['mean', 'meanz', 'min', 'pm-4', 'pm-1', 'pm0', 'pm0.5', med]
units = ['raw', 'sd', 'hr'] + (['fte', 'fte75', 'fte90'] if board == 'oll' else [])
rows = []
for rule in rules:
    f = rule_scores(B, rule); o = np.argsort(-f, kind='stable'); lead = np.where(tg == o[0], o[1], o[0]); tau = f[lead]
    for unit in units:
        c, d = solve_score_rule(B, rule, tg, unit); W = unit_weights(B, unit, tg); eff = d * W
        for i, t in enumerate(tg):
            tot = np.nansum(eff[i]); top = float(np.nanmax(eff[i]) / tot) if np.isfinite(c[i]) and tot > 0 else np.nan
            for j in range(m):
                rows.append(dict(board=board, target=int(t), model=B.models[t], init_rank_board=int(t) + 1, rule_name=rule, unit=unit, task=B.tasks[j], gain=float(d[i, j]), effort=float(eff[i, j]), s_pt=float(B.S[t, j]),
                                 ceiling=float(B.U[j]), tau=float(tau[i]), f_target=float(f[t]), binding_rival=int(lead[i]), binding_rival_model=B.models[lead[i]], C1=float(c[i]), top_task_share=top))
    print(board, rule, flush=True)
pd.DataFrame(rows).to_parquet(out, index=False)
