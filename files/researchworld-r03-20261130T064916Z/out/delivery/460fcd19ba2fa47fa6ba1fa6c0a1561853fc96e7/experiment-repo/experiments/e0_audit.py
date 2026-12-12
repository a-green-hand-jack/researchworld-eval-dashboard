"""E0 audit (story claim C1): size, observed fraction, spectrum and effective rank of every matrix used.
For each matrix: M models, N tasks, observed fraction; the spectrum of the pairwise-complete correlation matrix of the history-standardised columns
(share of variance of the first 1, 2, 3, 5, 10 components, participation ratio (sum l)^2 / sum l^2); the effective FA rank on the full matrix by the
1-SE rule of E9 (5-fold held-out marginal log-likelihood of whole rows, ranks 0..min(16, N//2); smallest r whose mean is within one paired SE of the best);
the per-task-type counts (MTEB matrices only; the LLM boards have no task types).
usage: python3 experiments/e0_audit.py <out.csv>"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block, get_sparse
from mteb_matrix import build_matrix
import llm_boards
from infer import Preproc
from fa import FA

out = sys.argv[1]
tt = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "data", "derived", "task_types.csv")).drop_duplicates("task").set_index("task").type

def audit(name, X, tasks, rank=True):
    X = np.asarray(X, float); M, N = X.shape
    Xs = Preproc("none").fit(X).forward(X)
    C = pd.DataFrame(Xs).corr(min_periods=5).values
    C = np.where(np.isnan(C), 0.0, C); np.fill_diagonal(C, 1.0)
    lam = np.sort(np.clip(np.linalg.eigvalsh(C), 0, None))[::-1]; sh = np.cumsum(lam) / lam.sum()
    row = dict(matrix=name, M=M, N=N, obs_frac=float(np.isfinite(X).mean()), **{f"var_share_{j}": float(sh[j - 1]) for j in (1, 2, 3, 5, 10) if j <= N},
               participation_ratio=float(lam.sum() ** 2 / (lam ** 2).sum()))
    if rank:
        t0 = time.time(); R = list(range(0, min(16, N // 2) + 1)); folds = np.array_split(np.random.default_rng(0).permutation(M), 5); ll = {}
        for r in R:
            v = np.zeros(M)
            for f in folds:
                tr = np.setdiff1d(np.arange(M), f); v[f] = FA(r).fit(Xs[tr]).loglik(Xs[f])
            ll[r] = v
        mean = {r: ll[r].mean() for r in R}; rb = max(mean, key=mean.get)
        se = {r: (ll[rb] - ll[r]).std(ddof=1) / np.sqrt(M) for r in R}
        row.update(r_argmax=rb, r_1se=min(r for r in R if mean[r] >= mean[rb] - se[r]), max_rank_tried=R[-1], rank_seconds=time.time() - t0)
    if tasks is not None:
        ty = pd.Series([tt.get(t, "unknown") for t in tasks]).value_counts()
        row["task_types"] = ";".join(f"{k}:{v}" for k, v in ty.items())
    print(row, flush=True)
    return row

rows = []
X, T, SD, canon = build_matrix()
rows.append(audit("mteb_full", X.values, list(X.columns), rank=False))
for b in ("A", "E"):
    B = get_block(b); rows.append(audit(f"mteb_block_{b}", B["X"], B["tasks"]))
B = get_sparse(); rows.append(audit("mteb_sparse_B", B["X"], B["tasks"]))
for n in ("oll", "helm", "livebench"):
    B = llm_boards.get(n); rows.append(audit(n, B["X"], None))
pd.DataFrame(rows).to_csv(out, index=False); print("done")
