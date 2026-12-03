"""E5b (H5): error by degree bin (bias contribution, squared-bias share, noise-variance share) for OLS(z,f), OLS(z,s), engineered OLS, Oracle.
Same cells as E5; R=200 own draws (not the E5 replicates). Output: results/e05b/part_i.csv, one row per cell x estimator x degree bin."""
import argparse, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gatesim.runner import Cache, build_design, crc
from gatesim.mechanisms import Mechanism
from gatesim import hubs
import e05_graphs as e5
from common import flat, RESULTS

FEATS = {"OLS_lin_f": "lin_f", "OLS_lin_s": "lin_s", "OLS_eng": "eng", "Oracle": "oracle"}
R = 200

ap = argparse.ArgumentParser()
ap.add_argument("--part", type=int, default=0); ap.add_argument("--nparts", type=int, default=1); ap.add_argument("--limit", type=int, default=None)
a = ap.parse_args()
cells = e5.make_cells()
per = -(-len(cells) // a.nparts)
mine = list(enumerate(cells))[a.part * per:(a.part + 1) * per][: a.limit]
outdir = os.path.join(RESULTS, "e05b")
os.makedirs(outdir, exist_ok=True)
cache = Cache(); rows = []; t0 = time.time()
for ci, cfg in mine:
    gkey, (A, info, ctx) = cache.get_graph(cfg["graph"])
    n = ctx.n
    design = build_design(cfg["design"], A, info, cache, gkey)
    mech = Mechanism(**cfg["mech"], seed=crc(gkey, "mech")).bind(ctx)
    order = np.argsort(-ctx.d, kind="stable")
    rank = np.empty(n, int); rank[order] = np.arange(n)
    grp = np.where(rank < 0.05 * n, "top5", np.where(rank < 0.5 * n, "mid", "bottom50"))
    for e, fs in FEATS.items():
        if fs == "oracle" and mech.kind == "market":
            pass
        rng_a = np.random.default_rng([crc(gkey, repr(sorted(cfg["design"].items())), "hubs-assign")])
        rng_n = np.random.default_rng([crc(gkey, "hubs-noise")])
        r = hubs.decompose(ctx, mech, design, fs, cfg["sigma"], R, rng_a, rng_n)
        sq, w2 = r["ebar"] ** 2, r["w2"]
        for g in ("top5", "mid", "bottom50"):
            m = grp == g
            rows.append(dict(cell=ci, **flat(cfg), estimator=e, deg_group=g, pop_share=m.mean(), mean_deg=float(ctx.d[m].mean()),
                             bias_contrib=float(r["ebar"][m].sum() / n), net_bias=float(r["ebar"].mean()),
                             sqbias_share=float(sq[m].sum() / max(sq.sum(), 1e-300)), var_share=float(w2[m].sum() / w2.sum()),
                             tau_hat_mean=float(r["tau_hat_check"].mean()), sd_tau_hat=float(r["tau_hat_check"].std(ddof=1))))
    print(f"e05b part {a.part} cell {ci} {time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv(os.path.join(outdir, f"part_{a.part}.csv"), index=False)
print(f"DONE e05b part {a.part}: {len(mine)} cells in {time.time()-t0:.0f}s", flush=True)
