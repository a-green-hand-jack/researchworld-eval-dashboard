"""Table 1 / A-T1 inputs: board summaries and HELM per-subject n_q and eps.  python3 code/scripts/05_data_tables.py OUTDIR"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *
out = sys.argv[1]; os.makedirs(out, exist_ok=True); rows = []
for B in (load_oll(DATA + '/openllm/contents.parquet'), load_helm_board(DATA + '/helm/v1.13.0')):
    for t in range(B.m):
        rows.append(dict(board=B.name, task=B.tasks[t], n_models=B.n, mean=B.S[:, t].mean(), sd=B.sigma[t], min=B.S[:, t].min(), max=B.S[:, t].max(), ceiling=B.U[t],
                         n_q=(B.meta['nq'][t] if B.name == 'helm' else np.nan), eps=(B.eps[t] if B.name == 'helm' else np.nan),
                         share_of_models_tied_with_task_max=float((B.S[:, t] >= B.S[:, t].max() - 1e-12).mean())))
    top = np.sort(B.S.mean(1))[::-1]
    print(B.name, 'n', B.n, 'm', B.m, 'top-1 mean', top[0], 'top-2', top[1], 'gap', top[0] - top[1])
pd.DataFrame(rows).to_csv(os.path.join(out, 'board_tasks.csv'), index=False)
