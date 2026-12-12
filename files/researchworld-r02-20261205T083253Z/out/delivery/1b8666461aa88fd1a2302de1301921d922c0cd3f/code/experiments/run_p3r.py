"""P3 follow-up (docs/P3_PREREGISTRATION_2.md): C2 region volumes at the restricted set only, new replicates, proposal version 2.
For each replicate (index rep0 .. rep0+reps-1, disjoint from the replicates 0..39 of run_size.py; same population, same sizing) the npts test points are drawn at random among the test points with min yhat >= 0.5/D
(the restricted set of the P3 test), then region volumes under the three measures are estimated as in run_size.py, with proposal version 2 and N draws.
usage: python code/experiments/run_p3r.py OUT.parquet --cell D10_n500_k100 --reps 100 --npts 40 --procs 8 [--rep0 1000] [--N 100000]"""
import argparse, sys, os, time, json, re
from multiprocessing import Pool
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from dataclasses import replace
from cpc.configs import grid, BASE
from cpc.gen import Population, draw_replicate
from cpc.methods import default_methods
from cpc.volume import region_sizes

def cell_cfg(cell):
    """grid cell, or (P3 extension beyond the grid, docs/P3_PREREGISTRATION_3.md) D<D>_n500_k<kappa> with a kappa that is not in the grid: BASE with that D and kappa (same construction as the grid cells)"""
    g = grid()
    if cell in g: return g[cell]
    m = re.fullmatch(r"D(\d+)_n500_k(\d+)", cell)
    if not m: raise KeyError(cell)
    return replace(BASE, D=int(m.group(1)), n_cal=500, kappa=float(m.group(2)))

def one(args):
    cell, rep, npts, N, eps_ait, eps = args
    cfg = cell_cfg(cell); pop = Population(cfg); d, f = draw_replicate(pop, rep)
    Xf, Yf, Yhf = d["fit"]; Xc, Yc, Yhc = d["cal"]; Xt, Yt, Yht = d["test"]
    ms = [m for m in default_methods(eps) if m.conformal]
    for m in ms: m.fit(Yhf, Yf); m.calibrate(Yhc, Yc, cfg.alpha)
    rng = np.random.default_rng(np.random.SeedSequence([cfg.cell_seed, rep, 11])); qual = np.flatnonzero(Yht.min(1) >= 0.5 / cfg.D)
    if len(qual) < npts: raise RuntimeError(f"{cell} rep {rep}: only {len(qual)} qualifying test points")
    idx = rng.choice(qual, npts, replace=False); rows = []
    for i in idx:
        out = region_sizes(ms, Yht[i], rng, N=N, mu_true=pop.mu(Xt[i:i+1])[0], eps_ait=eps_ait, version=2)
        for mn, r in out.items(): rows.append(dict(cell=cell, rep=rep, pt=int(i), method=mn, min_yhat=float(Yht[i].min()), n_qualifying=int(len(qual)), **r))
    return rows

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--cell", required=True); ap.add_argument("--reps", type=int, default=100); ap.add_argument("--rep0", type=int, default=1000)
    ap.add_argument("--npts", type=int, default=40); ap.add_argument("--procs", type=int, default=4); ap.add_argument("--N", type=int, default=100000)
    ap.add_argument("--eps_ait", type=float, default=1e-3); ap.add_argument("--eps", type=float, default=1e-3); a = ap.parse_args(); t0 = time.time()
    with Pool(a.procs) as p: res = p.map(one, [(a.cell, a.rep0 + r, a.npts, a.N, a.eps_ait, a.eps) for r in range(a.reps)], chunksize=1)
    df = pd.DataFrame([r for x in res for r in x])
    for c in df.columns:      # stored compactly: the 100 MB archive limit of the venue
        if c.startswith(("ess", "vol", "min_yhat")): df[c] = df[c].astype("float32")
    df.to_parquet(a.out, compression="zstd", compression_level=19)
    json.dump(dict(vars(a), seconds=time.time() - t0, proposal_version=2), open(a.out.replace(".parquet", "_cfg.json"), "w")); print("done", time.time() - t0)
