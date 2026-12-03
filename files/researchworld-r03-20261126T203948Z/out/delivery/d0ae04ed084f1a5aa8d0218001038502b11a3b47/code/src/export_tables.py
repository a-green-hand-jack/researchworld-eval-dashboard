"""Concatenate per-run summary tables (decomposition, paired, influence, tau) into results/ with matrix and split columns, and derive kstar_tau.
usage: python -m src.export_tables OUT_DIR 'matrix|split|SUM_DIR' [...]
kstar_tau: first k with mean Kendall tau (random selection, PPCA) >= (1 - eps) * tau(kmax), eps in {5,10,20}%."""
import sys, os
import numpy as np, pandas as pd
from .rules import first_k

out = sys.argv[1]; acc = {n: [] for n in ('decomposition', 'decomposition_with_olsfac', 'decomposition_model_arms', 'paired', 'influence', 'tau')}; kt = []
for spec in sys.argv[2:]:
    matrix, split, sm = spec.split('|')
    for n in acc:
        f = os.path.join(sm, n + '.csv')
        if os.path.exists(f):
            d = pd.read_csv(f); d.insert(0, 'split', split); d.insert(0, 'matrix', matrix); acc[n].append(d)
    t = pd.read_csv(os.path.join(sm, 'tau.csv')); t = t[(t.sel == 'random') & (t.arm == 'ppca')].sort_values('k')
    for eps in (0.05, 0.1, 0.2):
        kt.append(dict(matrix=matrix, split=split, eps=eps, kstar_tau=first_k(list(t.k), -t['mean'].values, -(1 - eps) * t['mean'].values[-1]),
                       tau_at_kmax=t['mean'].values[-1], kmax=int(t.k.max())))
for n, v in acc.items():
    if v: pd.concat(v).to_csv(os.path.join(out, n + '.csv'), index=False)
pd.DataFrame(kt).to_csv(os.path.join(out, 'kstar_tau.csv'), index=False); print(pd.DataFrame(kt).round(3).to_string())
