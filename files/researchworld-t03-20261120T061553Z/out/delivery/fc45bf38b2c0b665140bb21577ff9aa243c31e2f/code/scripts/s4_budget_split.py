"""S4 (budget-matched alternative): one run at budget B against the average of 4 independent runs at B/4, scored by exact top-3 against phi*.
From the R=20 raw arrays (phi/<arm>/<budget>): the 20 reruns of the B/4 budget form 5 disjoint groups of 4; the averaged vector is the mean of the 4 phi-hat.
Pairs: (x0.25 x4 vs x1) and (x1 x4 vs x4). Writes results/s4_budget_split_R20.csv, pooled over the 3 model seeds per dataset x model
(cluster bootstrap over seeds, then instances). usage: s4_budget_split.py [--work /hutian/work/cells] [--out results]"""
import argparse, glob, os, re
import numpy as np, pandas as pd
from shapaudit.metrics import exact_topk
ap = argparse.ArgumentParser(); ap.add_argument("--work", default="/hutian/work/cells"); ap.add_argument("--out", default="results"); ap.add_argument("--nboot", type=int, default=500)
a = ap.parse_args(); rng = np.random.default_rng(0)
ARMS = ["kshap_default", "kshap_l1off", "perm", "covert_lee"]; PAIRS = [("x0.25", "x1"), ("x1", "x4")]; K = 3
per = {}
for c in sorted(glob.glob(f"{a.work}/*_dfull_*_s[012]")):
    cell = os.path.basename(c)
    if "_logit" in cell: continue
    z = np.load(f"{c}/runs_R20.npz"); ps = np.load(f"{c}/meta.npz")["phi_star"]
    g = re.sub(r"_s\d$", "", cell)
    for arm in ARMS:
        for small, big in PAIRS:
            S = z[f"phi/{arm}/{small}"]; Bg = z[f"phi/{arm}/{big}"]            # (inst, R, d)
            avg = S.reshape(S.shape[0], 5, 4, -1).mean(2)                       # (inst, 5, d)
            r_avg = exact_topk(avg, ps[:, None, :], K).mean(1)                  # per instance
            r_one = exact_topk(Bg, ps[:, None, :], K).mean(1)
            r_small = exact_topk(S, ps[:, None, :], K).mean(1)
            per.setdefault((g, arm, small, big), []).append((r_one, r_avg, r_small))
rows = []
for (g, arm, small, big), L in per.items():
    one = [x[0] for x in L]; avg = [x[1] for x in L]; sm = [x[2] for x in L]
    d = [o - v for o, v in zip(one, avg)]
    m = lambda xs: float(np.mean([x.mean() for x in xs]))
    bs = []
    for _ in range(a.nboot):
        idx = rng.choice(len(L), len(L)); t = []
        for i in idx:
            j = rng.choice(len(d[i]), len(d[i])); t.append(d[i][j].mean())
        bs.append(np.mean(t))
    rows.append(dict(group=g, arm=arm, B_small=small, B_big=big, n_seeds=len(L), r3_one_run_at_B=m(one), r3_avg4_at_B4=m(avg), r3_single_at_B4=m(sm),
                     diff_one_minus_avg=m(d), diff_lo=np.percentile(bs, 2.5), diff_hi=np.percentile(bs, 97.5)))
R = pd.DataFrame(rows); R.to_csv(f"{a.out}/s4_budget_split_R20.csv", index=False)
print(R.round(3).to_string())
