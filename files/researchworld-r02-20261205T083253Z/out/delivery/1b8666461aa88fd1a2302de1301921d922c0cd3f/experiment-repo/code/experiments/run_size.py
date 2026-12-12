"""C2: region size under three reference measures (+ excess mass over the oracle HPD region of equal volume), synthetic Dirichlet cells.
usage: python code/experiments/run_size.py OUT.parquet --cell base --reps 40 --npts 60 --procs 4 [--N 20000] [--eps_ait 1e-3]"""
import argparse, sys, os, time, json
from multiprocessing import Pool
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.configs import grid
from cpc.gen import Population, draw_replicate
from cpc.methods import default_methods, SplitScore
from cpc.volume import region_sizes

def one(args):
    cell, rep, npts, N, eps_ait, eps = args
    cfg = grid()[cell]; pop = Population(cfg); d, f = draw_replicate(pop, rep)
    Xf, Yf, Yhf = d["fit"]; Xc, Yc, Yhc = d["cal"]; Xt, Yt, Yht = d["test"]
    ms = [m for m in default_methods(eps) if m.conformal]
    for m in ms: m.fit(Yhf, Yf); m.calibrate(Yhc, Yc, cfg.alpha)
    rng = np.random.default_rng(np.random.SeedSequence([cfg.cell_seed, rep, 7])); idx = rng.choice(len(Xt), npts, replace=False)
    rows = []
    for i in idx:
        out = region_sizes(ms, Yht[i], rng, N=N, mu_true=pop.mu(Xt[i:i+1])[0], alpha_true=pop.alpha_x(Xt[i:i+1])[0] if cfg.law == "dirichlet" and cfg.count_m == 0 else None, eps_ait=eps_ait)
        for mn, r in out.items():
            rows.append(dict(cell=cell, rep=rep, pt=int(i), method=mn, min_yhat=float(Yht[i].min()), **r))
    return rows

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--cell", default="base"); ap.add_argument("--reps", type=int, default=40)
    ap.add_argument("--npts", type=int, default=60); ap.add_argument("--procs", type=int, default=4); ap.add_argument("--N", type=int, default=20000)
    ap.add_argument("--eps_ait", type=float, default=1e-3); ap.add_argument("--eps", type=float, default=1e-3); a = ap.parse_args(); t0 = time.time()
    with Pool(a.procs) as p: res = p.map(one, [(a.cell, r, a.npts, a.N, a.eps_ait, a.eps) for r in range(a.reps)], chunksize=1)
    df = pd.DataFrame([r for x in res for r in x])
    for c in df.columns:      # stored compactly: the 100 MB archive limit of the venue
        if c.startswith(("ess", "oracle_mass", "mass")): df[c] = df[c].astype("float32")
    df.to_parquet(a.out, compression="zstd", compression_level=19)
    json.dump(dict(vars(a), seconds=time.time() - t0), open(a.out.replace(".parquet", "_cfg.json"), "w")); print("done", time.time() - t0)
