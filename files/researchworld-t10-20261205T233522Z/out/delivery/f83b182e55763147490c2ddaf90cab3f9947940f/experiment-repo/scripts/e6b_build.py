"""E6b step 1 (DESIGN v3-B): synthetic pools with known V_r/sigma^2 and the cell list results/e6b_cells.csv.
Pools: f ~ N(0,1), g = 0.5 + f + c*h_s(f) (shape h_s in {quad, sine}, orthonormalised; V_r = c^2 nominal), Y = g + N(0,1);
M = 200000 rows per pool (target of a run = the pool mean, same as E3/E4), seed 20261210 per pool.  Saved as data/e4/pools/syn_<shape>_c<c2>.npz.
results/e6b_pools.csv records the full-pool out-of-fold V_r/sigma^2 of the 7-dof spline (the quantity the diagnostic estimates; below nominal
c^2 because a 3-knot cubic spline does not represent the shape exactly) next to the nominal c^2.
Cells: synthetic n in {100,300,1000}, N=10n, R=5000; benchmark headline cells of E3 (affine+spline), R=5000.
Usage: python3 scripts/e6b_build.py"""
import sys, os, csv, zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from src import synth as Sy, theory as T

M = 200000
os.makedirs("data/e4/pools", exist_ok=True)
pools, cells = [], []
for shape in ("quad", "sine"):
    for c2 in (0.0, 0.03, 0.1, 0.3):
        name = f"syn_{shape}_c{str(c2).replace('.', 'p')}"
        d = Sy.DGP("gauss", shape, c2)
        rng = np.random.default_rng(np.random.SeedSequence([20261210, zlib.crc32(name.encode())]))
        f, g, Y = (a[0] for a in d.draw(rng, 1, M))
        np.savez_compressed(f"data/e4/pools/{name}.npz", Y=Y, f=f, X=np.zeros((M, 0)))
        ea = T.oof_sq_err("affine", f[:, None], Y); es = T.oof_sq_err("spline3", f[:, None], Y)
        pools.append(dict(name=name, shape=shape, c2_nominal=c2, M=M, Vr_over_sigma2_spline3=ea.mean() / es.mean() - 1,
                          sigma2_spline3=es.mean(), var_Y=Y.var()))
        for n in (100, 300, 1000):
            cells.append(dict(dataset=f"e4_{name}", n=n, N=10 * n, R=5000, learners="affine;spline", headline=0))
HEAD = {"alphafold": (1000, 1000), "galaxies": (1000, 3000), "gene_expression": (1000, 10000),
        "census_income": (1000, 30000), "census_healthcare": (1000, 30000), "census_education": (1000, 30000)}
for ds, (n, N) in HEAD.items():
    cells.append(dict(dataset=ds, n=n, N=N, R=5000, learners="affine;spline", headline=1))
for fn, rows in (("results/e6b_pools.csv", pools), ("results/e6b_cells.csv", cells)):
    with open(fn, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(pools), "pools,", len(cells), "cells")
for p in pools: print(p["name"], round(p["Vr_over_sigma2_spline3"], 4))
