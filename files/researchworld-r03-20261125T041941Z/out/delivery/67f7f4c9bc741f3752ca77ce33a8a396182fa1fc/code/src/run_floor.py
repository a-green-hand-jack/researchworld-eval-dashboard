"""k = N floor: error of the factor model when every OTHER benchmark of the test row is revealed (leave-one-benchmark-out),
same splits / transform / rank as the corresponding run_experiment run (rank read from its meta.json).
Also writes <name>_floorcells.npz (per-row, per-benchmark squared errors) read by floor_same.py.
Records have the usual schema with sel='floor', imp='fa', k=N-1 (nt = N cells, each predicted from the other N-1).
The history is re-sampled with its own rng stream when it exceeds --mmax rows (identical to the main run only for boards
with <= mmax history rows).   python3 src/run_floor.py --board B --split S [--kfold --max_test --mmax --transform --tag]
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards
import protocol as P
from bsp import Transform, FA

ap = argparse.ArgumentParser()
ap.add_argument("--board"); ap.add_argument("--split"); ap.add_argument("--out", default="results/raw")
ap.add_argument("--transform", default="z"); ap.add_argument("--kfold", type=int, default=0); ap.add_argument("--max_test", type=int, default=0)
ap.add_argument("--mmax", type=int, default=2000); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--tag", default="")
ap.add_argument("--minobs", type=int, default=0)
a, _ = ap.parse_known_args()
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board, "helm_lite": boards.helm_board, "olb2_sub": boards.olb2_sub_board,
          "bcb_complete": lambda: boards.bcb_board("complete"), "bcb_instruct": lambda: boards.bcb_board("instruct")}
B = BOARDS[a.board]()
if a.minobs:
    B.hist_ok = (~np.isnan(B.X)).sum(1) >= a.minobs
N = B.N
name = f"{a.board}__{a.split}__{a.transform}{a.tag}"
ranks = {f["fold"]: f["rank"] for f in json.load(open(f"{a.out}/{name}.meta.json"))["folds"]}
folds = P.make_splits(B, a.split, kfold=(a.kfold or None), seed=a.seed, max_test=a.max_test or None)
rng = np.random.default_rng(a.seed + 99)
recs = []
cells = dict(fold=[], row=[], e=[], e0=[], enat=[])
for i, (te, hi) in enumerate(folds):
    hist = hi if len(hi) <= a.mmax else np.sort(rng.choice(hi, a.mmax, replace=False))
    Xh = B.X[hist]
    tf = Transform(a.transform).fit(Xh)
    fa = FA(ranks[i], kappa=1.0, seed=i).fit(tf.forward(Xh))
    Zt = tf.forward(B.X[te])
    n = len(te)
    pred = np.zeros((n, N))
    for j in range(N):
        S = [c for c in range(N) if c != j]
        zm, _ = fa.post_static(S, Zt[:, S])
        pred[:, j] = fa.mu[j] + zm @ fa.L[j]
    pnat = tf.inverse(pred)
    e = ((pnat - B.X[te]) / tf.nat_sd) ** 2
    e0 = ((tf.nat_mu[None] - B.X[te]) / tf.nat_sd) ** 2
    cells["fold"].append(np.full(n, i)); cells["row"].append(te.astype(int))
    cells["e"].append(e.astype(np.float32)); cells["e0"].append(e0.astype(np.float32))
    cells["enat"].append(((pnat - B.X[te]) ** 2).astype(np.float32))
    for r_ in range(n):
        recs.append(dict(fold=i, row=int(te[r_]), fam=B.family[te[r_]], sel="floor", imp="fa", k=N - 1, sse=float(e[r_].sum()),
                         sse0=float(e0[r_].sum()), nt=N, nat_sse=np.nan, pv=np.nan, draw=0))
    print("fold", i, n, flush=True)
pd.DataFrame(recs).to_parquet(f"{a.out}/{name}_floor.records.parquet")
# cell-level errors (n_rows x N), for floor_same.py (same-target floor)
np.savez_compressed(f"{a.out}/{name}_floorcells.npz", **{k: np.concatenate(v) for k, v in cells.items()})
print("done")
