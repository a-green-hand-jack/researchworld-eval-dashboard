"""Run the cold-start protocol on one board.
usage: python3 -I run_board.py BOARD OUT_DIR [--split-type lfo|lomo] [--n-splits N] [--seed S] [--mode random|category]
Writes OUT_DIR/<BOARD>__<split-type>[__mode]/{per_case,rank,theory,fold_info}.parquet"""
import sys, os, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import protocol

ap = argparse.ArgumentParser()
ap.add_argument("board"); ap.add_argument("out")
ap.add_argument("--split-type", default="lfo"); ap.add_argument("--n-splits", type=int, default=20)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--mode", default="random")
ap.add_argument("--selectors", default="random,strat,reliab,pivqr,wrapper,ours,ours_cv")
ap.add_argument("--imputers", default="colmean,offset,ridge,knn,fa,facv,pcr")
ap.add_argument("--d-rand", type=int, default=200); ap.add_argument("--d-slow", type=int, default=50)
ap.add_argument("--boards-dir", default="results/boards"); ap.add_argument("--tag", default="")
a = ap.parse_args()

X = pd.read_csv(f"{a.boards_dir}/{a.board}_scores.csv", index_col=0)
tasks = pd.read_csv(f"{a.boards_dir}/{a.board}_tasks.csv")
models = pd.read_csv(f"{a.boards_dir}/{a.board}_models.csv")
groups = models.family.values if a.split_type == "lfo" else np.arange(len(models))
splits = protocol.make_splits(X.shape[1], a.n_splits, 0.3, a.seed, tasks.category.values, a.mode)
t0 = time.time()
res = protocol.run_protocol(X.values, groups, tasks.category.values, splits, a.selectors.split(","),
                            a.imputers.split(","), seed=a.seed, D_rand=a.d_rand, D_slow=a.d_slow, verbose=True)
name = f"{a.board}__{a.split_type}" + ("" if a.mode == "random" else f"__{a.mode}") + a.tag
os.makedirs(f"{a.out}/{name}", exist_ok=True)
for k, v in res.items():
    v.to_parquet(f"{a.out}/{name}/{k}.parquet")
pd.to_pickle(splits, f"{a.out}/{name}/splits.pkl")
print("done", name, round(time.time() - t0, 1), "s", {k: v.shape for k, v in res.items()}, flush=True)
