"""E5: price of learning g, crossover n*.  DESIGN v2.1 section B.  Usage: python3 -u scripts/run_e5.py OUT_CSV NPROC [R]
One row per (a=V_r/sigma^2, n, r=N/n, method): mean squared error about the exact mean (paired, same draws), ratio to
PPI++ (paired SE over repetitions), mean z-width ratio and coverage."""
import sys, csv, time
import numpy as np
from multiprocessing import Pool
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src import synth as Sy, e5

A = [0.03, 0.05, 0.1, 0.3, 1.0]
NS = [10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 700, 1000, 1500]
RS = [1, 3, 10, 30]
DEGS = [2, 3, 5, 8]
NCAP = 15000
R_BY_A = {0.03: 40000, 0.05: 40000, 0.1: 20000, 0.3: 20000, 1.0: 20000}  # DESIGN v2.1-B


def work(args):
    a, n, r, R = args
    N = n * r
    degs = [d for d in DEGS if d + 1 <= int(0.8 * n) - 1]  # need training rows > parameters
    d = Sy.DGP("unif", c2=a)
    names, err, wid, cov = e5.run_cell(d, n, N, R, degs)
    ip = names.index("ppipp"); rows = []
    for j, m in enumerate(names):
        q = err[:, j] / err[:, ip]
        w = wid[:, j] / wid[:, ip]
        # ratio of mean squared errors and its SE by the delta method on paired (e_m, e_ppipp)
        em, ep = err[:, j], err[:, ip]
        rat = em.mean() / ep.mean()
        se = np.std(em - rat * ep, ddof=1) / np.sqrt(R) / ep.mean()
        rows.append(dict(a=a, n=n, r=r, N=N, R=R, method=m, mse=em.mean(), mse_ratio_vs_ppipp=rat, mse_ratio_se=se,
                         width_ratio_vs_ppipp=w.mean(), width_ratio_se=w.std(ddof=1) / np.sqrt(R), coverage=cov[:, j].mean()))
    return rows


if __name__ == "__main__":
    out, nproc = sys.argv[1], int(sys.argv[2]); Rs = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0  # Rs scales R (smoke tests)
    jobs = [(a, n, r, int(R_BY_A[a] * Rs)) for a in A for n in NS for r in RS if n * r <= NCAP]
    jobs.sort(key=lambda j: -(j[3] * j[1] * (1 + j[2])))
    rows, t0 = [], time.time()
    with Pool(nproc) as p:
        for k, rr in enumerate(p.imap_unordered(work, jobs)):
            rows += rr
            if k % 10 == 0: print(f"{time.time()-t0:.0f}s {k+1}/{len(jobs)}", flush=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("done", len(rows), len(jobs), "cells")
