"""C6: effect of the number of aggregated tasks m on cost-to-first (HELM-MMLU sub-boards: random task subsets, board re-sorted by the subset mean).
For each m' and subset the per-target cost ratio rule/mean is taken (targets ranked 2+), and summarised by its median over targets.
python3 code/scripts/50_msweep_helm.py OUTFILE.csv [NSUB]"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from rankrules import solve_borda
out = sys.argv[1]; NSUB = int(sys.argv[2]) if len(sys.argv) > 2 else 100
H = load_helm_board(DATA + '/helm/v1.13.0'); rng = np.random.default_rng(0); rows = []
def sub(cols):
    S = H.S[:, cols]; o = np.argsort(-S.mean(1), kind='stable')
    return Board('hsub', S[o], np.ones(len(cols)), [H.tasks[c] for c in cols], [H.models[i] for i in o], None, None)
for mp in (3, 5, 9, 15, 27, 57):
    nsub = 1 if mp == 57 else NSUB
    for s in range(nsub):
        cols = np.sort(rng.choice(H.m, mp, replace=False)) if mp < 57 else np.arange(57); B = sub(cols); t = np.arange(1, B.n)
        rules = ['mean', 'min', 'pm-1', 'pm0', f'trim{(mp - 1) // 2}'] + ([f'trim{mp // 4}'] if 5 <= mp <= 15 else [])
        for unit in ('raw', 'sd', 'hr'):
            c = {r: solve_score_rule(B, r, t, unit)[0] for r in rules}
            if mp <= 15 and s < 20:                               # exact Borda, fewer subsets
                w = unit_weights(B, unit, t); c['borda'] = np.array([solve_borda(B.S, p, w[i], U=B.U)[0] for i, p in enumerate(t)])
            for r, v in c.items():
                if r == 'mean': continue
                ok = np.isfinite(v) & (c['mean'] > 0); rr = v[ok] / c['mean'][ok]
                rows.append(dict(m=mp, subset=s, unit=unit, rule=r, median_ratio=float(np.median(rr)), gm_ratio=float(np.exp(np.log(np.maximum(rr, 1e-12)).mean())),
                                 share_cheaper=float((rr < 1 - 1e-9).mean()), median_cost=float(np.median(v[ok])), median_cost_mean=float(np.median(c['mean'][ok]))))
        print(mp, s, flush=True) if s % 20 == 0 else None
pd.DataFrame(rows).to_csv(out, index=False); print('HUTIAN_WAKE: msweep helm done', flush=True)
