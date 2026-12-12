"""Metadata-only comparator (k = 0): predict every benchmark of a new model from free metadata (log size, release date)
with a per-benchmark ridge regression fitted on the history rows; same splits, same z-unit error as run_experiment.
Writes results/raw/<board>__<split>__z_meta.records.parquet with sel='none', imp='meta', k=0 (and 'metafam' = metadata
ridge fitted on the family-mean-free history; kept simple: only 'meta').
python src/run_meta.py --board mteb_eng --split lofo [--kfold N --max_test M]"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards, protocol as P

ap = argparse.ArgumentParser()
ap.add_argument("--board", required=True)
ap.add_argument("--split", required=True)
ap.add_argument("--kfold", type=int, default=0)
ap.add_argument("--max_test", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/raw")
a = ap.parse_args()
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board, "helm_lite": boards.helm_board, "olb2_sub": boards.olb2_sub_board,
          "bcb_complete": lambda: boards.bcb_board("complete"), "bcb_instruct": lambda: boards.bcb_board("instruct")}
B = BOARDS[a.board]()
folds = P.make_splits(B, a.split, kfold=(a.kfold or None), seed=a.seed, max_test=a.max_test or None)
F = B.meta[["logp", "year"]].values.astype(float)
recs = []
for fi, (te, hi) in enumerate(folds):
    Fh = F[hi]
    mu_f, sd_f = np.nanmean(Fh, 0), np.nanstd(Fh, 0) + 1e-9

    def feat(Fx):
        Z = np.where(np.isnan(Fx), mu_f, Fx)
        Z = (Z - mu_f) / sd_f
        return np.c_[np.ones(len(Z)), Z, Z[:, 0] * Z[:, 1], Z ** 2]

    Xh, Xt = B.X[hi], B.X[te]
    mu, sd = np.nanmean(Xh, 0), np.nanstd(Xh, 0) + 1e-9
    Ah, At = feat(Fh), feat(F[te])
    pred = np.tile(mu, (len(te), 1))
    for j in range(B.N):
        ok = ~np.isnan(Xh[:, j])
        if ok.sum() < 20:
            continue
        A, y = Ah[ok], (Xh[ok, j] - mu[j]) / sd[j]
        idx = np.random.default_rng(fi * 1000 + j).permutation(len(y))
        parts = np.array_split(idx, 5)
        best, be = 1.0, np.inf
        for lam in (0.1, 1, 10, 100, 1000):
            e = 0.0
            for p in parts:
                tr = np.setdiff1d(idx, p)
                w = np.linalg.solve(A[tr].T @ A[tr] + lam * np.eye(A.shape[1]), A[tr].T @ y[tr])
                e += ((A[p] @ w - y[p]) ** 2).sum()
            if e < be:
                best, be = lam, e
        w = np.linalg.solve(A.T @ A + best * np.eye(A.shape[1]), A.T @ y)
        pred[:, j] = mu[j] + sd[j] * (At @ w)
    for i, r in enumerate(te):
        e = ((pred[i] - Xt[i]) / sd) ** 2
        e0 = ((mu - Xt[i]) / sd) ** 2
        recs.append(dict(fold=fi, row=int(r), fam=B.family[r], sel="none", imp="meta", k=0, sse=float(e.sum()),
                         sse0=float(e0.sum()), nt=B.N, nat_sse=float(((pred[i] - Xt[i]) ** 2).sum()), pv=np.nan, draw=0))
os.makedirs(a.out, exist_ok=True)
d = pd.DataFrame(recs)
d.to_parquet(f"{a.out}/{a.board}__{a.split}__z_meta.records.parquet")
print(a.board, a.split, "rows", len(d), "skill", round(1 - d.sse.sum() / d.sse0.sum(), 3))
