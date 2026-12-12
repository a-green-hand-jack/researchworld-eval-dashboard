"""E2 (HELM): the price of first place against the number of tasks m, on random subsets of the 57 subjects (same 79 models).
Usage: run_e2_helm.py OUT_CSV --m 6,10,15 --draws 20 --targets 30 [--rules ...] [--Bsig 0.25,0.5,1,2] [--seed 0] [--nproc 2]
Target set: top-N by the full 57-subject macro mean (fixed across draws).  Boost budget B is in units of the per-task sigma (or points with --points 1) computed
once on the full 57 x 79 board; reach_j = min(s_j + B sigma_j, 100).  Subsets are drawn with default_rng([seed, m, draw]) so every
rule sees the same subsets."""
import sys, os, argparse, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P, solvers as SV

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--m", default="6,10,15,20,30,45,57"); ap.add_argument("--draws", type=int, default=20)
ap.add_argument("--targets", type=int, default=30); ap.add_argument("--rules", default="mean,median,min,borda,plurality")
ap.add_argument("--Bsig", default="0.25,0.5,1,2"); ap.add_argument("--points", type=int, default=0, help="1: budgets --Bsig are in score points, not sigma"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--nproc", type=int, default=2)
args = ap.parse_args()
bd = BD.load_helm(); S_full = bd.S; N, M = S_full.shape
sigma = np.ones(S_full.shape[1]) if args.points else S_full.std(axis=0)
order = np.argsort(-bd.official()); targets = [int(i) for i in order[:args.targets]]
Bs = [float(x) for x in args.Bsig.split(",")]; rules = args.rules.split(",")
tasks = [(int(m), d) for m in args.m.split(",") for d in range(1 if int(m) >= M else args.draws)]

def work(job):
    m, d = job
    rng = np.random.default_rng([args.seed, m, d])
    idx = np.arange(M) if m >= M else np.sort(rng.choice(M, size=m, replace=False))
    S = S_full[:, idx]; sg = sigma[idx]; a = np.ones(len(idx)) / len(idx)
    rows = []
    for t in targets:
        for rule in rules:
            aa = a if rule == "mean" else None
            s0 = SV.stats_snapshot()
            bst = P.bstar(rule, S, t, a=aa, scale=sg, tol=0.005)
            sb = SV.stats_delta(s0)
            for B in Bs:
                s1 = SV.stats_snapshot(); r = P.price(rule, S, t, P.make_reach(S[t], B, scale=sg), a=aa); sd = SV.stats_delta(s1)
                rows.append(dict(m=m, draw=d, target=bd.models[t], rule=rule, Bsig=B, bstar_sig=bst, milp_n=sd["n"] + sb["n"],
                                 milp_notopt=sd["limit_sol"] + sd["limit_nosol"] + sd["other"] + sb["limit_sol"] + sb["limit_nosol"] + sb["other"], **r))
    return rows

if __name__ == "__main__":
    t0 = time.time(); out = []
    with Pool(args.nproc) as pool:
        for i, rows in enumerate(pool.imap_unordered(work, tasks)):
            out += rows; print(i, len(tasks), round(time.time() - t0), flush=True)
    pd.DataFrame(out).to_csv(args.out, index=False); print("done")
