"""E6 (HELM): P(first) of the exact minimum-depth plan under binomial score noise, and the depth needed for confidence.
se_ij = 100 sqrt(p(1-p)/n_j) with p the observed accuracy of model i on subject j (n_j from HELM instance counts); noise is independent across (model, subject),
Gaussian, scores clipped to [0,100].  For each target (official top-N, not first under the rule) and rule: exact plan on a pessimistic board (rivals raised by c * sqrt(se_r^2+se_t^2) per cell, c on a grid;
c=0 is the deterministic exact plan), P(first) of that plan on the true board under noise by Monte Carlo (R draws, strict, ties lose); reports P at c=0, the baseline
P with no investment, and the smallest c with P >= 0.9 / 0.95 and its depth and breadth (NaN if none up to c=6 or the ceiling).
Usage: run_e6.py OUT_CSV [--targets 30] [--R 500] [--rules ...] [--seed 0]"""
import sys, os, argparse, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P, solvers as sv
from ltb.rules import aggregate
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--targets", type=int, default=30); ap.add_argument("--R", type=int, default=500)
ap.add_argument("--rules", default="mean,median,min,borda,plurality"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--nproc", type=int, default=2)
args = ap.parse_args()
bd = BD.load_helm(); S = bd.S; N, m = S.shape; n = bd.n_items; p = np.clip(S / 100, 1e-4, 1 - 1e-4)
SE = 100 * np.sqrt(p * (1 - p) / n[None, :]); order = np.argsort(-bd.official()); targets = [int(i) for i in order[:args.targets]]
CGRID = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0]
def agg(rule, X):
    return aggregate("lin", X, a=np.ones(m) / m) if rule == "mean" else aggregate(rule, X)
def p_first(rule, t, Sbase, rng, R):
    wins = 0
    for _ in range(R):
        X = np.clip(Sbase + SE * rng.standard_normal(Sbase.shape), 0, 100); A = agg(rule, X)
        wins += A[t] > np.delete(A, t).max()
    return wins / R
def work(t):
    rows = []
    for rule in args.rules.split(","):
        rng = np.random.default_rng([args.seed, t, sum(map(ord, rule))]); a = np.ones(m) / m if rule == "mean" else None
        A0 = agg(rule, S)
        if A0[t] > np.delete(A0, t).max(): continue
        reach = P.make_reach(S[t], 100.0); rec = dict(target=bd.models[t], rule=rule, p_none=p_first(rule, t, S, rng, args.R)); res = []
        for c in CGRID:
            Sc = np.minimum(S + c * np.sqrt(SE ** 2 + SE[t][None, :] ** 2), 100.0); Sc[t] = S[t]    # pessimistic board: rivals up by c * SE of the difference
            plan = P._solve(rule, sv.Inst(Sc, t, reach), Sc, a=a)
            if plan is None: res.append((c, np.nan, np.nan, np.nan)); continue
            Sb = S.copy(); Sb[t] = S[t] + plan["delta"]; pf = p_first(rule, t, Sb, rng, args.R)
            res.append((c, float(plan["delta"].sum()), plan["k"], pf))
            if pf >= 0.95: break
        rec.update(depth_c0=res[0][1], k_c0=res[0][2], p_first_c0=res[0][3], max_c_tried=res[-1][0])
        for thr in (0.9, 0.95):
            ok = [r for r in res if r[3] >= thr]
            rec[f"c_{int(thr*100)}"] = ok[0][0] if ok else np.nan; rec[f"depth_{int(thr*100)}"] = ok[0][1] if ok else np.nan; rec[f"k_{int(thr*100)}"] = ok[0][2] if ok else np.nan
        rows.append(rec)
    return rows
if __name__ == "__main__":
    t0 = time.time(); out = []
    with Pool(args.nproc) as pool:
        for i, r in enumerate(pool.imap_unordered(work, targets)): out += r; print(i, len(targets), round(time.time() - t0), flush=True)
    pd.DataFrame(out).to_csv(args.out, index=False); print("done")
