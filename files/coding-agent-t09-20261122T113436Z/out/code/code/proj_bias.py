"""Noise-free projection bias of the OLS estimators: B(z) = c'(X'X)^{-1} X' mu(z) - tau, averaged over K treatment draws.
This is the exact conditional bias given z (OLS is linear in Y; noise has mean zero). Compares with the empirical bias in summary.csv.
usage: python proj_bias.py worlds.txt out.csv   (worlds.txt: world names, one per line; specs read from results/raw/*.meta.json)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from gate import dgp, estimators as E, runner

raw = "/work/results/raw"
names = [l.strip() for l in open(sys.argv[1]) if l.strip()]
out = sys.argv[2]; K = 30
rows = []
for name in names:
    m = json.load(open(f"{raw}/{name}.meta.json"))
    w = dgp.World(m["spec"]); F = E.Features(w); n = w.n
    for di, d in enumerate(m["designs"]):
        cid, Kc, lp1, lp0, cut = runner.design_info(w, d)
        Bs = {}
        for k in range(K):
            rng = np.random.default_rng([7, di, k, int(m["spec"]["seed"])])
            z = runner.draw_z(d, cid, Kc, rng)
            g, c, g2 = F.expo(z)
            Y = np.column_stack([w.mu(z, f, r, rho) for (f, r, rho) in m["dgps"]])
            for nm in ["frac", "count", "hop2"]:
                X = F.X(nm, z, g, c, g2)
                est, *_ = E.ols_all(X, Y, F.models[nm], __import__("scipy.sparse", fromlist=["x"]).identity(n, format="csr"))
                Bs.setdefault(nm, []).append(est - np.array(m["taus"]))
        for nm, v in Bs.items():
            v = np.array(v)
            for j, (f, r, rho) in enumerate(m["dgps"]):
                rows.append(dict(world=name, design=d["kind"], p=d["p"], form=f, r=r, rho=rho, estimator=nm, proj_bias=v[:, j].mean(), proj_bias_sd=v[:, j].std(), K=K))
pd.DataFrame(rows).to_csv(out, index=False)
print("wrote", out, len(rows))
