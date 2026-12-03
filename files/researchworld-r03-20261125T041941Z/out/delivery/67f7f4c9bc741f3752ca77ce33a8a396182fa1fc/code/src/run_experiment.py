"""Run the selector x imputer x k grid for one board and split.
python run_experiment.py --board mteb_eng --split lofo --out results/raw [--transform z] [--kfold N] ..."""
import argparse, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards, protocol as P

ap = argparse.ArgumentParser()
ap.add_argument("--board", required=True)
ap.add_argument("--split", required=True, choices=["lofo", "lomo", "temporal", "window"])
ap.add_argument("--win", default="0.5,0.75", help="window split: test = dense rows with date quantile in (lo, hi], history before lo")
ap.add_argument("--out", default="results/raw")
ap.add_argument("--transform", default="z")
ap.add_argument("--kfold", type=int, default=0, help="0 = leave one out (family / model)")
ap.add_argument("--max_test", type=int, default=0)
ap.add_argument("--mmax", type=int, default=2000)
ap.add_argument("--n_random", type=int, default=5)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--selectors", default="")
ap.add_argument("--imputers", default="")
ap.add_argument("--rank", type=int, default=0)
ap.add_argument("--tag", default="")
ap.add_argument("--partition", type=int, default=0, help="1: candidates = random half of benchmarks, targets = other half")
ap.add_argument("--part_seed", type=int, default=0)
ap.add_argument("--cand", default="", help="explicit candidate columns (names, comma separated; @mmlu = all mmlu_* columns, @rest = every other column)")
ap.add_argument("--targets", default="", help="explicit target columns, same syntax")
ap.add_argument("--minobs", type=int, default=0, help="history rows need >= this many observed cells (default: board rule)")
ap.add_argument("--miss", type=float, default=0.0, help="extra MCAR missingness in the history cells (sweep)")
ap.add_argument("--rand_all", type=int, default=0, help="1: the random selector also runs the kernel / ens imputers on wide boards (N > 45)")
ap.add_argument("--noise", type=float, default=0.0, help="SNR ladder: add independent N(0, noise^2 sd_j^2) to every observed cell (history and test), sd_j = column sd")
ap.add_argument("--tau2", type=float, default=0.0, help="drift variance for the Aout_drift selector")
ap.add_argument("--hl", type=float, default=0.0, help="H6: recency weights exp(-age/h) on the history rows of the imputers, h = hl * (history rows); 0 = unweighted")
ap.add_argument("--hl_mode", default="full", choices=["full", "mean"], help="H6: full = weighted fa / kernel / knn; mean = ablation, the fa imputer with recency-weighted column means only")
ap.add_argument("--save_preds", type=int, default=1)
ap.add_argument("--save_draws", type=int, default=0, help="also save the predictions and masks of every random draw (key random#<draw>); no effect on the records")
a = ap.parse_args()

BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board, "helm_lite": boards.helm_board, "olb2_sub": boards.olb2_sub_board,
          "bcb_complete": lambda: boards.bcb_board("complete"), "bcb_instruct": lambda: boards.bcb_board("instruct")}
B = BOARDS[a.board]()
if a.noise:
    nr = np.random.default_rng(1234)
    B.X = B.X + a.noise * np.nanstd(B.X, 0)[None, :] * nr.normal(size=B.X.shape)
N = B.N
if a.minobs:
    B.hist_ok = (~np.isnan(B.X)).sum(1) >= a.minobs


def cols(spec):
    out = []
    for t in spec.split(","):
        if t == "@mmlu":
            out += [j for j, n in enumerate(B.tasks) if n.startswith("mmlu_")]
        elif t == "@rest":
            out += [j for j, n in enumerate(B.tasks) if not n.startswith("mmlu_")]
        else:
            out.append(B.tasks.index(t))
    return sorted(set(out))


cand_idx = cols(a.cand) if a.cand else None
target_idx = cols(a.targets) if a.targets else None
ks = [k for k in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30] if k <= N - 2]
sels = a.selectors.split(",") if a.selectors else P.SELECTORS + ["oracle"] + (["exh"] if N <= 20 else [])
imps = a.imputers.split(",") if a.imputers else P.IMPUTERS
cfg = dict(transform=a.transform, selectors=sels, imputers=imps, n_random=a.n_random, save_draws=bool(a.save_draws), mmax=a.mmax,
           rank=a.rank or None, cv_reps=1, partition=bool(a.partition) or cand_idx is not None, part_seed=a.part_seed, cand_idx=cand_idx,
           target_idx=target_idx, miss=a.miss, tau2=a.tau2, hl=a.hl or None, hl_mode=a.hl_mode,
           random_imputers=[m for m in imps if a.rand_all or not (m in ("kernel", "ens") and N > 45 and N != 6)])
folds = P.make_splits(B, a.split, kfold=(a.kfold or None), seed=a.seed, max_test=a.max_test or None,
                       win=tuple(float(x) for x in a.win.split(",")) if a.split == "window" else None)
name = f"{a.board}__{a.split}__{a.transform}{a.tag}"
os.makedirs(a.out, exist_ok=True)
print(name, "N", N, "folds", len(folds), "test rows", sum(len(t) for t, _ in folds), "ks", ks, flush=True)
rng = np.random.default_rng(a.seed)
recs, extras, allp = [], [], {}
t0 = time.time()
for i, (te, hi) in enumerate(folds):
    r, p, e = P.run_fold(B, te, hi, ks, cfg, rng, i, log=sys.stdout)
    recs += r
    extras.append(e)
    if a.save_preds:
        for key, v in p.items():
            allp.setdefault(key, []).append(v)
    if (i + 1) % 5 == 0:
        pd.DataFrame(recs).to_parquet(f"{a.out}/{name}.records.parquet")
pd.DataFrame(recs).to_parquet(f"{a.out}/{name}.records.parquet")
json.dump(dict(board=a.board, split=a.split, transform=a.transform, ks=ks, N=N, tasks=B.tasks,
               folds=extras, args=vars(a), secs=time.time() - t0), open(f"{a.out}/{name}.meta.json", "w"), default=str)
if a.save_preds:
    rows = np.concatenate([t for t, _ in folds])
    np.savez_compressed(f"{a.out}/{name}.preds.npz", rows=rows, truth=B.X[rows].astype(np.float32),
                        **{"|".join(map(str, k)): np.concatenate(v) for k, v in allp.items()})
print("done", time.time() - t0, flush=True)
