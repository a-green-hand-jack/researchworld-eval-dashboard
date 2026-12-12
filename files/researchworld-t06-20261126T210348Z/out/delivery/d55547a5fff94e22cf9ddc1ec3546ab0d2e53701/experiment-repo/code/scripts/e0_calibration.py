"""E0: calibration of the attack search against the exhaustive minimum on tiny instances.

Instances: 4 items, n_pp votes per item pair, drawn from real votes (mth, mtg, arena, nba) or from
a *synthetic* BT generator (labelled synthetic; never evidence about real leaderboards).  Every
pair-order conclusion with Delta!=0 is attacked by deletion and by flip; exhaustive search up to
kmax votes gives the exact minimum (None if it exceeds kmax: censored, reported as such).
usage: e0_calibration.py SOURCE SEED0 NINST [--npp 6] [--kmax 8]
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
import btlib as B, data, exact, attacks

ap = argparse.ArgumentParser()
ap.add_argument("source"); ap.add_argument("seed0", type=int); ap.add_argument("ninst", type=int)
ap.add_argument("--npp", type=int, default=6); ap.add_argument("--kmax", type=int, default=8)
ap.add_argument("--out", default=None)
args = ap.parse_args()


def real_instance(v, rng, npp, nitems=4, min_votes=None):
    cnt = np.zeros((len(v.items),) * 2)
    np.add.at(cnt, (v.i, v.j), 1)
    cnt = cnt + cnt.T
    for _ in range(200):
        items = rng.choice(len(v.items), nitems, replace=False)
        sub = cnt[np.ix_(items, items)] + np.eye(nitems) * 1e9
        if (sub >= npp).all(): break
    else:
        return None
    sel = []
    for x in range(nitems):
        for y in range(x + 1, nitems):
            a, b = items[x], items[y]
            idx = np.where(((v.i == a) & (v.j == b)) | ((v.i == b) & (v.j == a)))[0]
            sel += list(rng.choice(idx, npp, replace=False))
    return v.subset(np.isin(np.arange(v.n), sel))


def synth_instance(rng, npp, nitems=4):
    th = rng.normal(0, 0.5, nitems)
    i, j, y = [], [], []
    for a in range(nitems):
        for b in range(a + 1, nitems):
            p = 1 / (1 + np.exp(-(th[a] - th[b])))
            for _ in range(npp):
                u = rng.random()
                y.append(2 if u < 0.25 else (0 if rng.random() < p else 1)); i.append(a); j.append(b)
    return data.Votes(i, j, y, np.arange(len(y)), list(range(nitems)), meta=dict(name="synthetic"))


rows = []
t0 = time.time()
base = None
if args.source == "mth": base = data.mtbench_human()
elif args.source == "mtg": base = data.mtbench_gpt4()
elif args.source == "arena": base = data.arena55k()
elif args.source == "nba": base = None
for n in range(args.ninst):
    rng = np.random.default_rng(args.seed0 + n)
    if args.source == "synthetic": tv = synth_instance(rng, args.npp)
    elif args.source == "nba":
        ss = data.nba_seasons(1990, 2015); yr = int(rng.choice(sorted(ss)))
        tv = real_instance(ss[yr], rng, min(args.npp, 3))   # ~2-4 games per pair per season
        if tv is not None and args.npp > 3:
            tv = None
    else: tv = real_instance(base, rng, args.npp)
    if tv is None: continue
    P = tv.problem(); b0 = P.fit(); iu, dl, se = P.all_deltas(b0)
    for s in range(len(dl)):
        if abs(dl[s]) < 1e-9: continue
        a, b = (iu[0][s], iu[1][s]) if dl[s] > 0 else (iu[1][s], iu[0][s])
        for bud in ["delete", "flip"]:
            r = attacks.best_attack(P, b0, a, b, bud, strategies=("g1", "g01", "n1"), refine=True)
            ex = exact.exact_min(P, a, b, bud, kmax=args.kmax)
            rows.append(dict(source=args.source, inst=args.seed0 + n, N=P.N, npp=args.npp, pair=f"{a}-{b}",
                             z=abs(dl[s]) / se[s], budget=bud, k_exact=np.nan if ex is None else ex,
                             exact_censored=ex is None, k_found=r["k"],
                             **{f"k_{k}": v for k, v in r["strat"].items()}))
    print(args.source, n, len(rows), "%.0fs" % (time.time() - t0), flush=True)
out = args.out or os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e0_{args.source}_{args.seed0}.csv")
pd.DataFrame(rows).to_csv(out, index=False)
print("wrote", out, len(rows))
