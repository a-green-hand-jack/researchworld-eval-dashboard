"""Parametric-bootstrap reference (tau_PB, Brief rev. 4): outcomes regenerated from the FITTED model on the same comparison graph
(same i, j, position/home covariate, same N), then the identical claim pipeline (run_claims.one: k_lin / one-shot / greedy, exact verified).
Generator: Davidson (win / tie / loss) fitted to the real data where the data have ties (Arena, MT-Bench), so the simulated tie rate matches;
logistic BT with home covariate for NBA (no ties). The leaderboard fitted to the simulated data is the same BT-half-win as everywhere else.
usage: run_pb.py DATASET OUT.csv REP0 NREP [CLAIMS]     rows carry dataset=pb_<DATASET>, rep.
Per replicate the claim set is all pairs among the top-K of the replicate's own fit (CLAIMS, default: all15 MT, all20 Arena, all12 NBA)."""
import sys
import numpy as np, pandas as pd
from dataclasses import replace
from lbstab import bt, attacks as A, davidson as D
import run_claims as rc

ds, out, rep0, nrep = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
mode = sys.argv[5] if len(sys.argv) > 5 else ("all" if ds.startswith("mtbench") else "all12" if ds.startswith("nba") else "all20")
V0 = rc.load(ds)
ties = bool(np.any(V0.y == 0.5))
if ties:
    par = D.Dav(V0).fit()
    P = V0.P
    ti = par[V0.i] + par[P] * V0.c; tj = par[V0.j]; lnu = par[P + 1]
    eta = np.stack([ti, tj, lnu + 0.5 * (ti + tj)]); pr = np.exp(eta - eta.max(0)); pr /= pr.sum(0)   # rows: i wins, j wins, tie
    print("generator Davidson, nu =", float(np.exp(lnu)), "sim tie rate", float(pr[2].mean()), "real", float(np.mean(V0.y == 0.5)), flush=True)
else:
    beta = A.Attacker(V0).beta_hat
    pw = 1 / (1 + np.exp(-(beta[V0.i] - beta[V0.j] + beta[V0.P] * V0.c)))
rows = []
for rep in range(rep0, rep0 + nrep):
    rng = np.random.default_rng(20261204 + 7919 * rep)
    if ties:
        u = rng.random(V0.N); y = np.where(u < pr[0], 1.0, np.where(u < pr[0] + pr[1], 0.0, 0.5))
    else:
        y = (rng.random(V0.N) < pw).astype(float)
    V = replace(V0, y=y, cluster=None)
    at = A.Attacker(V)
    rc.G.update(name="pb_" + ds, V=V, at=at, Bv=None, Bc=None)
    for ci, cl in enumerate(rc.claim_list(V, at.beta_hat, mode)):
        for r in rc.one((ci, cl, ["remove", "flip_pooled"], 0, ["vote"], 0)):
            r["rep"] = rep; rows.append(r)
    pd.DataFrame(rows).to_csv(out, index=False); print("rep", rep, len(rows), flush=True)
