"""Ablations on a z-stratified conclusion subsample.

Variants (k = refit-verified votes, strategies g1+g01, pruned, min):
  base_delete, base_flip              tie='half' (reference)
  flip_tie                            reversals may also move win<->tie (cost 1 each)
  inject                              add k new votes (rigging-style) instead of deleting/flipping
  delete_pair, flip_pair              only votes between the two items may be touched
  drop_delete, drop_flip              ties removed from the data before fitting (tie='drop')
  top20_delete, top20_flip            (arena only) data restricted to the 20 top-ranked items
usage: e4_ablations.py DATASET [--npairs 100] [--procs 3] [--seasons A:B]
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import btlib as B, data, attacks

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--npairs", type=int, default=100)
ap.add_argument("--procs", type=int, default=3); ap.add_argument("--seasons", default="2000:2015")
args = ap.parse_args()
_G = {}


def pair_mask(P, a, b):
    return (P.I == a) | (P.J == a) | (P.I == b) | (P.J == b)


def pair_only(P, a, b):
    return ((P.I == a) & (P.J == b)) | ((P.I == b) & (P.J == a))


def work(job):
    P, b0, Pd, bd0 = _G["P"], _G["b0"], _G["Pd"], _G["bd0"]
    a, b, s, tag = job
    row = dict(a_idx=a, b_idx=b)
    ok = lambda r: r["k"]
    S = ("g1", "g01")
    RF = dict(refine=True)
    row["base_delete"] = attacks.best_attack(P, b0, a, b, "delete", S, **RF)["k"]
    row["base_flip"] = attacks.best_attack(P, b0, a, b, "flip", S, **RF)["k"]
    row["flip_tie"] = attacks.best_attack(P, b0, a, b, "flip+tie", S, **RF)["k"]
    row["inject"] = attacks.best_attack(P, b0, a, b, "inject", S, **RF)["k"]
    al = pair_only(P, a, b)
    if al.any():
        row["delete_pair"] = attacks.best_attack(P, b0, a, b, "delete", S, allowed=al, cap=P.N, **RF)["k"]
        row["flip_pair"] = attacks.best_attack(P, b0, a, b, "flip", S, allowed=al, cap=P.N, **RF)["k"]
    else:
        row["delete_pair"] = row["flip_pair"] = np.nan
    # tie-dropped data: same conclusion if the sign is unchanged
    dd = bd0[a] - bd0[b]
    if dd > 0:
        row["drop_delete"] = attacks.best_attack(Pd, bd0, a, b, "delete", S, **RF)["k"]
        row["drop_flip"] = attacks.best_attack(Pd, bd0, a, b, "flip", S, **RF)["k"]
        iu, dl, se = _G["dd_all"]
        row["drop_z"] = dd / se[s]
    else:
        row["drop_delete"] = row["drop_flip"] = row["drop_z"] = np.nan
    return s, row


def run(v, label):
    P = v.problem(); b0 = P.fit(); iu, dl, se = P.all_deltas(b0)
    Pd = v.problem(tie="drop"); bd0 = Pd.fit(); iud, dld, sed = Pd.all_deltas(bd0)
    _G.update(P=P, b0=b0, Pd=Pd, bd0=bd0, dd_all=(iud, dld, sed))
    z = np.abs(dl) / se
    n = min(args.npairs, len(z)); order = np.argsort(z)
    pick = order[np.unique(np.linspace(0, len(z) - 1, n).astype(int))]
    pick = [s for s in pick if abs(dl[s]) > 1e-9]
    jobs = []
    for s in pick:
        a, b = int(iu[0][s]), int(iu[1][s])
        if dl[s] < 0: a, b = b, a
        jobs.append((a, b, int(s), label))
    if args.procs > 1:
        with Pool(args.procs) as pool: out = pool.map(work, jobs, chunksize=2)
    else:
        out = [work(j) for j in jobs]
    rows = []
    for (a, b, s, _), (_, row) in zip(jobs, out):
        r = dict(dataset=v.meta["name"], slice=label, a=v.items[a], b=v.items[b], z=z[s],
                 n_eff=4 / se[s] ** 2, direct=float(P.C[pair_only(P, a, b)].sum()), N=P.N)
        r.update(row); rows.append(r)
    df = pd.DataFrame(rows)
    return df


def top20(v):
    P = v.problem(); b0 = P.fit(); top = np.argsort(-b0[: P.d])[:20]
    sel = np.isin(v.i, top) & np.isin(v.j, top)
    sv = v.subset(sel); return sv


if __name__ == "__main__":
    t0 = time.time(); out = []
    if args.dataset == "nba":
        a, b = args.seasons.split(":")
        for yr, v in sorted(data.nba_seasons(int(a), int(b)).items()):
            out.append(run(v, str(yr))); print(yr, "%.0fs" % (time.time() - t0), flush=True)
    else:
        v = {"arena": data.arena55k, "mth": data.mtbench_human, "mtg": data.mtbench_gpt4}[args.dataset]()
        out.append(run(v, args.dataset))
        if args.dataset == "arena":
            sv = top20(v); sv.meta["name"] = "arena55k_top20"
            args.npairs = 190
            out.append(run(sv, "arena_top20"))
    path = os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e4_{args.dataset}.csv")
    pd.concat(out).to_csv(path, index=False); print("wrote", path, "%.0fs" % (time.time() - t0))
