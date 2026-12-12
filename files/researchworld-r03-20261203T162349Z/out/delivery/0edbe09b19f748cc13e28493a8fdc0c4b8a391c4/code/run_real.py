"""Run the held-out-model protocol on one dataset/split scheme and write per-case results.
usage: python run_real.py DATASET SCHEME [--folds 10] [--seed 0] [--rand 10] [--target-frac F] [--out DIR]"""
import numpy as np, warnings, argparse, os, sys, time
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hbp.data import LOADERS
from hbp.protocol import run, spearman_table, SELS, KS_DEFAULT
from hbp import core
ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("scheme")
ap.add_argument("--folds", type=int, default=10); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--rand", type=int, default=10); ap.add_argument("--target-frac", type=float, default=None)
ap.add_argument("--max-train", type=int, default=None); ap.add_argument("--target-type", default=None)
ap.add_argument("--ks", type=str, default=None); ap.add_argument("--sels", type=str, default=None)
ap.add_argument("--hist-mask", type=float, default=None, help="drop this fraction of the training cells (sparser history)")
ap.add_argument("--sub-bench", type=int, default=None, help="use a random subset of this many benchmarks (seeded by --seed)")
ap.add_argument("--preds", type=str, default=None)
ap.add_argument("--grid", type=str, default=None, help="restrict a predictor's hyper-parameter grid, e.g. fa=3 or ridge=0.1,1.0")
ap.add_argument("--tag", default="", help="suffix added to the output name (ablations)")
ap.add_argument("--out", default="/hutian/repo/results/raw")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
ds = LOADERS[a.dataset]()
if a.sub_bench:
    cols = np.sort(np.random.default_rng([a.seed, 17]).choice(ds["X"].shape[1], a.sub_bench, replace=False))
    ds["X"] = ds["X"][:, cols]; ds["tasks"] = [ds["tasks"][c] for c in cols]
    if ds.get("types") is not None: ds["types"] = [ds["types"][c] for c in cols]
ks = [int(x) for x in a.ks.split(",")] if a.ks else KS_DEFAULT
sels = a.sels.split(",") if a.sels else SELS
preds = a.preds.split(",") if a.preds else core.PREDICTORS
if a.grid:
    for g in a.grid.split(";"):
        nm, vals = g.split("=")
        core.GRIDS[nm] = [int(v) if nm in ("fa", "pcaridge", "knn") else float(v) for v in vals.split(",")]
t = time.time()
df, store = run(ds, a.scheme, n_folds=a.folds, seed=a.seed, ks=ks, n_rand=a.rand, sels=sels, preds=preds, target_frac=a.target_frac, max_train=a.max_train, target_type=a.target_type, hist_mask=a.hist_mask)
tag = f"{a.dataset}__{a.scheme}{'' if a.target_frac is None else '+tgt%g' % a.target_frac}{'' if a.target_type is None else '+type_' + a.target_type}{'' if a.max_train is None else '+M%d' % a.max_train}{'' if not a.hist_mask else '+hist%g' % a.hist_mask}{'' if not a.sub_bench else '+N%d' % a.sub_bench}{a.tag}__s{a.seed}"
df["scheme"] = df["scheme"] + ("" if not a.sub_bench else "+N%d" % a.sub_bench) + a.tag
df.to_parquet(f"{a.out}/{tag}__cases.parquet")
spearman_table(ds, store).to_parquet(f"{a.out}/{tag}__spearman.parquet")
print("done", tag, df.shape, f"{time.time()-t:.0f}s")
