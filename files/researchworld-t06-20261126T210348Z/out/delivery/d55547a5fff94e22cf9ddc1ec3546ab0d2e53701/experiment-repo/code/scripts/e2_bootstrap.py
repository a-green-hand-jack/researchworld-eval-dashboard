"""E2 (uncertainty): data bootstrap of the whole pipeline on a fixed conclusion subsample.

For each of B replicates: resample votes (clusters; the same cluster definition as E1), refit,
recompute z, n_eff and the attack sizes (strategies g01 + prune and g1, min taken) for a fixed set of
item pairs (chosen once, stratified over z, seed fixed).  A conclusion is the order of the pair *as
found in that replicate*.  Output: results/e2_<dataset>.csv with one row per (replicate, pair).
usage: e2_bootstrap.py DATASET [--B 100] [--npairs 150] [--procs 3] [--seasons A:B] [--tie half]
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import btlib as B, data, boot, attacks

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--B", type=int, default=100)
ap.add_argument("--npairs", type=int, default=150); ap.add_argument("--procs", type=int, default=3)
ap.add_argument("--seasons", default="1947:2015"); ap.add_argument("--tie", default="half")
ap.add_argument("--budgets", default="delete,flip")
args = ap.parse_args()
BUD = args.budgets.split(",")
_G = {}


def work(job):
    r, s = job
    P, b0, iu, dl, se = _G["rep"][r]
    a, b = iu[0][s], iu[1][s]
    if dl[s] < 0: a, b = b, a
    if abs(dl[s]) < 1e-9: return dict(rep=r, pair=s, z=0.0, n_eff=4 / se[s] ** 2, delta=0.0)
    row = dict(rep=r, pair=s, z=abs(dl[s]) / se[s], n_eff=4 / se[s] ** 2, delta=abs(dl[s]))
    for bud in BUD:
        res = attacks.best_attack(P, b0, a, b, bud, strategies=("g1", "g01"), refine=True)
        row[f"k_{bud}"] = res["k"]
    return row


def run(v, label, seed):
    P0 = v.problem(tie=args.tie); b00 = P0.fit()
    iu0, dl0, se0 = P0.all_deltas(b00)
    rng = np.random.default_rng(seed)
    z = np.abs(dl0) / se0
    n = min(args.npairs, len(z))
    # stratify over z: sort by z, take evenly spaced ranks after a random offset
    order = np.argsort(z); pick = order[np.unique(np.linspace(0, len(z) - 1, n).astype(int))]
    M = boot.cluster_matrix(v)
    reps = {}
    for r in range(args.B):
        C = boot.resample_counts(v, rng, True, M)
        Pb = P0.with_counts(C)
        bb = Pb.fit(beta=b00)
        iu, dl, se = Pb.all_deltas(bb)
        reps[r] = (Pb, bb, iu, dl, se)
    _G["rep"] = reps
    jobs = [(r, int(s)) for r in range(args.B) for s in pick]
    if args.procs > 1:
        with Pool(args.procs) as pool: rows = pool.map(work, jobs, chunksize=8)
    else:
        rows = [work(j) for j in jobs]
    df = pd.DataFrame(rows); df["dataset"] = v.meta["name"]; df["slice"] = label
    df["a"] = [v.items[iu0[0][p]] for p in df.pair]; df["b"] = [v.items[iu0[1][p]] for p in df.pair]
    df["N"] = P0.N
    return df


if __name__ == "__main__":
    t0 = time.time(); out = []
    if args.dataset == "nba":
        a, b = args.seasons.split(":")
        for n, (yr, v) in enumerate(sorted(data.nba_seasons(int(a), int(b)).items())):
            out.append(run(v, str(yr), 5000 + n)); print(yr, "%.0fs" % (time.time() - t0), flush=True)
    else:
        v = {"arena": data.arena55k, "mth": data.mtbench_human, "mtg": data.mtbench_gpt4}[args.dataset]()
        out.append(run(v, args.dataset, 5000))
    path = os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e2_{args.dataset}.csv")
    pd.concat(out).to_csv(path, index=False); print("wrote", path, "%.0fs" % (time.time() - t0))
