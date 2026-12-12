"""Table 1: board metadata (n, m, board rule, grid epsilon, snapshot, licence note, top-1/top-2 gap vs sampling noise).  python3 code/scripts/99_board_meta.py OUTDIR"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from boards import *; from paths import DATA, RES
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
raw = pd.read_parquet(f'{DATA}/openllm/contents.parquet'); O = load_oll(f'{DATA}/openllm/contents.parquet'); H = load_helm_board(f'{DATA}/helm/v1.13.0'); q = json.load(open(f'{RES}/oll_nq.json'))['tasks']
fo = O.S.mean(1); fh = H.S.mean(1); nq = H.meta['nq']
se_h = np.sqrt((H.S * (1 - H.S) / nq[None]).sum(1)) / H.m                      # SE of the board mean of each model (independent binomial item noise)
se_gap_h = float(np.sqrt(se_h[0] ** 2 + se_h[1] ** 2))
Q = np.array([q[t]['n_q'] for t in OLL_COLS], float); sl = np.array([q[t]['slope_norm_per_raw'] for t in OLL_COLS]); A = O.meta[[c + ' Raw' for c in OLL_COLS]].values.astype(float)
se_o = np.sqrt(((sl[None] ** 2) * A * (1 - A) / Q[None]).sum(1)) / 6; se_gap_o = float(np.sqrt(se_o[0] ** 2 + se_o[1] ** 2))
rows = [dict(board='openllm', n_rows_snapshot=len(raw), n_models=O.n, m_tasks=O.m, scale='floor-normalised 0-100 per task (board columns)', board_rule='mean of the six floor-normalised task scores (Average)', grid_eps_points=f"{min(q[t]['eps_board_points'] for t in OLL_COLS):.4f}-{max(q[t]['eps_board_points'] for t in OLL_COLS):.4f} (1 item = slope/n_q; n_q 541-12032)",
             top1=O.models[0], top1_top2_gap_points=float(fo[0] - fo[1]), se_gap_points=se_gap_o, gap_over_se=float((fo[0] - fo[1]) / se_gap_o), snapshot='open-llm-leaderboard/contents @ 9c09a7cae43334062a82cb164f2ef255013dafa2 (2025-03-20); results @ aa81ecc38fdc5708254b833923368970efdf5ef5 (2025-03-15)',
             licence='no licence declared by the dataset cards (contents card has no licence field, results has no card); per-model Hub License column exists; recorded as undeclared'),
        dict(board='helm_mmlu', n_rows_snapshot=H.n, n_models=H.n, m_tasks=H.m, scale='accuracy 0-1 per subject', board_rule='unweighted mean accuracy over the 57 subjects', grid_eps_points=f'{(1 / nq.max()):.5f}-{(1 / nq.min()):.5f} accuracy (1 item = 1/n_q; n_q {int(nq.min())}-{int(nq.max())})',
             top1=H.models[0], top1_top2_gap_points=float(fh[0] - fh[1]), se_gap_points=se_gap_h, gap_over_se=float((fh[0] - fh[1]) / se_gap_h), snapshot='HELM MMLU benchmark_output/releases/v1.13.0 (summary date 2025-01-10; 303 files, ~11.4 MB)',
             licence='no licence declared for the score data (site and bucket); HELM code Apache-2.0; underlying cais/mmlu MIT')]
pd.DataFrame(rows).to_csv(f'{out}/board_meta.csv', index=False); print(pd.DataFrame(rows).T.to_string())
