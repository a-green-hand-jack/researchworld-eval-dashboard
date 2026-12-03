"""S4: one run at budget B against the average of R independent runs at B/R (same total coalitions), from the stored R=20 runs (no new explainer runs).
For every main cell (full-d, 3 seeds), arm in kshap_default / kshap_l1off / covert_lee, k in 1,3,5 and every (R, B/R -> B) pair of the stored budget grid
((R=2: x0.5 -> x1, x1 -> x2), (R=4: x0.25 -> x1, x1 -> x4, x4 -> x16)): the 20 stored runs of an instance at B/R are split in 20/R disjoint groups of R runs (no run reused),
each group's R attribution vectors are averaged, and r_avg = share of groups whose top-k of the average equals the exact top-k. Compared per instance with r_big (stored r of one run at B)
and r_small (one run at B/R). Pooled per dataset x model over the model seeds with the two-level cluster bootstrap of analyze_pooled.py (2000 resamples).
Writes results/avg_runs_instances.csv (per cell, instance, arm, k, pair) and results/avg_runs_summary.csv.
usage: PYTHONPATH=. python3 scripts/avg_runs.py [--nboot 2000]"""
import argparse, glob, json, os, re
import numpy as np, pandas as pd
from shapaudit import cells, metrics as M

ap = argparse.ArgumentParser(); ap.add_argument("--nboot", type=int, default=2000); ap.add_argument("--out", default="results"); ap.add_argument("--tag", default="R20")
a = ap.parse_args()
ARMS = ("kshap_default", "kshap_l1off", "covert_lee"); KS = (1, 3, 5); DELTA = 0.1
PAIRS = [(2, "x0.5", "x1"), (2, "x1", "x2"), (4, "x0.25", "x1"), (4, "x1", "x4"), (4, "x4", "x16")]   # (R, small budget, big budget = R x small)
cell_re = re.compile(r"^(?P<ds>.+)_dfull_(?P<model>lr|mlp|gbdt)_s(?P<seed>\d+)$")
rows = []
for f in sorted(glob.glob(f"{a.out}/tidy_*_{a.tag}.csv")):
    cell = os.path.basename(f)[len("tidy_"):-len(f"_{a.tag}.csv")]
    if not cell_re.match(cell): continue                                  # main cells only (full d, prob-scale models)
    cdir = f"{cells.WORK}/cells/{cell}"
    mz = np.load(f"{cdir}/meta.npz"); z = np.load(f"{cdir}/runs_{a.tag}.npz"); inst = z["inst"]; ps = mz["phi_star"][inst]
    for arm in ARMS:
        for R, bs_, bb in PAIRS:
            ks, kb = f"phi/{arm}/{bs_}", f"phi/{arm}/{bb}"
            if ks not in z.files or kb not in z.files: continue
            small = z[ks].astype(np.float64); big = z[kb].astype(np.float64); n, R20, d = small.shape
            g = R20 // R; avg = small[:, :g * R].reshape(n, g, R, d).mean(2)       # (n, groups, d): disjoint groups of R runs
            for k in KS:
                r_avg = M.exact_topk(avg, ps[:, None], k).mean(1)
                r_small = M.exact_topk(small, ps[:, None], k).mean(1); r_big = M.exact_topk(big, ps[:, None], k).mean(1)
                mean_ok = M.exact_topk(big.mean(1), ps, k)                         # top-k of the mean attribution at B is exact (False: bias, not noise)
                for i in range(n):
                    rows.append(dict(cell=cell, inst=int(inst[i]), arm=arm, k=k, R=R, b_small=bs_, b_big=bb, n_groups=g, r_small=r_small[i], r_avg=r_avg[i], r_big=r_big[i], mean_ok_big=bool(mean_ok[i])))
I = pd.DataFrame(rows)
m = I.cell.str.extract(cell_re); I["group"] = m.ds + "_dfull_" + m.model; I["seed"] = m.seed.astype(int)
I.drop(columns="seed").to_csv(f"{a.out}/avg_runs_instances.csv", index=False)

rng = np.random.default_rng(0); S = []
for (g, arm, k, R, bs_, bb), G in I.groupby(["group", "arm", "k", "R", "b_small", "b_big"]):
    G = G.reset_index(drop=True); seeds = G.seed.unique(); byseed = {s: np.flatnonzero(G.seed.values == s) for s in seeds}
    V = np.column_stack([G.r_small >= 1 - DELTA, G.r_avg >= 1 - DELTA, G.r_big >= 1 - DELTA, G.r_small, G.r_avg, G.r_big]).astype(float)
    def stat(Vs): return Vs.mean(0)
    est = stat(V); bs = []
    for _ in range(a.nboot):
        idx = np.concatenate([rng.choice(byseed[s], len(byseed[s])) for s in rng.choice(seeds, len(seeds))]); bs.append(stat(V[idx]))
    bs = np.array(bs)                                                             # columns: F_small F_avg F_big r_small r_avg r_big
    lo, hi = np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0)
    dr = bs[:, 4] - bs[:, 5]; dF = bs[:, 1] - bs[:, 2]
    bi = ~G.mean_ok_big.values.astype(bool); drb = (G.r_avg - G.r_big).values[bi]
    S.append(dict(group=g, arm=arm, k=k, R=R, b_small=bs_, b_big=bb, n=len(G), n_seeds=len(seeds),
                  F_single_small=est[0], F_single_small_lo=lo[0], F_single_small_hi=hi[0], F_avg=est[1], F_avg_lo=lo[1], F_avg_hi=hi[1], F_single_big=est[2], F_single_big_lo=lo[2], F_single_big_hi=hi[2],
                  dF_avg_minus_big=est[1] - est[2], dF_lo=np.percentile(dF, 2.5), dF_hi=np.percentile(dF, 97.5),
                  mean_r_single_small=est[3], mean_r_avg=est[4], mean_r_single_big=est[5], dr_avg_minus_big=est[4] - est[5], dr_lo=np.percentile(dr, 2.5), dr_hi=np.percentile(dr, 97.5),
                  share_mean_wrong_at_big=bi.mean(), dr_among_mean_wrong=drb.mean() if bi.any() else np.nan))
S = pd.DataFrame(S); S.to_csv(f"{a.out}/avg_runs_summary.csv", index=False); print(len(I), "instance rows;", len(S), "summary rows")
