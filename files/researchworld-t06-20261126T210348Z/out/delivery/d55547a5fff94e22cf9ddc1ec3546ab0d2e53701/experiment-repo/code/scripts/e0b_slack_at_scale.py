"""E0b: search slack at the real sizes, where the exhaustive minimum is out of reach.

For a z-stratified subsample of conclusions per dataset, compare strategies g1, g01, g03, n1 (each pruned)
with swap-refinement started from the best of them (single-unit exchanges, first-order screened, each
trial refit exactly).  slack_refine = (best_greedy - refined)/best_greedy: how much a stronger search
still removes.  Every size is refit-verified.
usage: e0b_slack_at_scale.py DATASET [--npairs 40] [--procs 3] [--seasons A:B]
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import btlib as B, data, attacks

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--npairs", type=int, default=40)
ap.add_argument("--procs", type=int, default=3); ap.add_argument("--seasons", default="2000:2015")
args = ap.parse_args(); _G = {}


def work(job):
    P, b0 = _G["P"], _G["b0"]
    a, b, s = job
    row = {}
    for bud in ["delete", "flip"]:
        t = time.time()
        r = attacks.best_attack(P, b0, a, b, bud, ("g1", "g01", "g03", "n1"), refine=True)
        row[f"k_{bud}"] = r["k"]
        for st, val in r["strat"].items(): row[f"k_{bud}_{st}"] = val
        row[f"time_{bud}"] = time.time() - t
    return s, row


def run(v, label):
    P = v.problem(); b0 = P.fit(); iu, dl, se = P.all_deltas(b0)
    _G.update(P=P, b0=b0)
    z = np.abs(dl) / se; n = min(args.npairs, len(z)); order = np.argsort(z)
    pick = order[np.unique(np.linspace(0, len(z) - 1, n).astype(int))]
    pick = [s for s in pick if abs(dl[s]) > 1e-9]
    jobs = []
    for s in pick:
        a, b = int(iu[0][s]), int(iu[1][s])
        if dl[s] < 0: a, b = b, a
        jobs.append((a, b, int(s)))
    if args.procs > 1:
        with Pool(args.procs) as pool: out = pool.map(work, jobs, chunksize=1)
    else: out = [work(j) for j in jobs]
    rows = []
    for (a, b, s), (_, row) in zip(jobs, out):
        r = dict(dataset=v.meta["name"], slice=label, a=v.items[a], b=v.items[b], z=z[s], n_eff=4 / se[s] ** 2, N=P.N)
        r.update(row); rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    t0 = time.time(); out = []
    if args.dataset == "nba":
        a, b = args.seasons.split(":")
        for yr, v in sorted(data.nba_seasons(int(a), int(b)).items()):
            if int(yr) % 3: continue
            out.append(run(v, str(yr))); print(yr, "%.0fs" % (time.time() - t0), flush=True)
    else:
        v = {"arena": data.arena55k, "mth": data.mtbench_human, "mtg": data.mtbench_gpt4}[args.dataset]()
        out.append(run(v, args.dataset))
    path = os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e0b_{args.dataset}.csv")
    pd.concat(out).to_csv(path, index=False); print("wrote", path, "%.0fs" % (time.time() - t0))
