"""Tier 2: Leverage SHAP against the other arms, r_3 by budget, pooled over model seeds (cluster bootstrap over seeds, then instances).
Writes results/leverage_budget_R20.csv from tidy_<cell>_T2.csv (leverage) and tidy_<cell>_R20.csv (the other arms). usage: leverage_summary.py [--out results]"""
import argparse, glob, os, re
import numpy as np, pandas as pd
ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results"); ap.add_argument("--nboot", type=int, default=500); a = ap.parse_args()
rng = np.random.default_rng(0)
rows = []
cells = sorted(set(re.sub(r"_s\d+$", "", os.path.basename(f)[5:-len("_T2.csv")]) + "|" + f for f in glob.glob(f"{a.out}/tidy_*_dfull_*_s?_T2.csv")))
groups = {}
for item in cells:
    g, f = item.split("|", 1); groups.setdefault(g, []).append(f)
for g, fs in groups.items():
    parts = []
    for f in fs:
        t2 = pd.read_csv(f); t1 = pd.read_csv(f.replace("_T2.csv", "_R20.csv"))
        t = pd.concat([t1[t1.arm.isin(["kshap_default", "kshap_l1off", "perm", "covert_lee"])], t2[t2.arm == "leverage"]])
        parts.append(t[t.k == 3].assign(seed=f[-8:-7]))
    T = pd.concat(parts)
    for (arm, b), s in T.groupby(["arm", "budget"]):
        per = {sd: x.groupby("inst").r.mean().values for sd, x in s.groupby("seed")}
        mean = np.mean([v.mean() for v in per.values()])
        seeds = list(per); bs = []
        for _ in range(a.nboot):
            m = []
            for sd in rng.choice(seeds, len(seeds)):
                v = per[sd]; m.append(rng.choice(v, len(v)).mean())
            bs.append(np.mean(m))
        rows.append(dict(group=g, arm=arm, budget=b, k=3, n_seeds=len(seeds), mean_r=mean, r_lo=np.percentile(bs, 2.5), r_hi=np.percentile(bs, 97.5)))
pd.DataFrame(rows).to_csv(f"{a.out}/leverage_budget_R20.csv", index=False)
print(len(rows), "rows")
