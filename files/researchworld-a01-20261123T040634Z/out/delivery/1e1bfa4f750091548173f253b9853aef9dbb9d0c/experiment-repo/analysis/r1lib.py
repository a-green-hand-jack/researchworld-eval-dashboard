"""R1 detail rows (shared by verdicts.py and aprime.py): per board, rule and c, the paired difference in breadth fraction k/m to the mean family at b = c * median B* of the mean family.
An infeasible plan counts as breadth fraction 1 (lower bound); targets already first under either rule are dropped."""
import numpy as np, pandas as pd
from stats import cluster_mean_ci
from families import fam_map
MEDT = ["median", "plurality", "copeland"]


def r1_detail(r1all, NB, BOARD, mode="own", seed=21):
    detail = []
    for name, r in r1all.groupby("board"):
        b, fam = fam_map(name)
        ref = "meanh" if name == "m39" else "mean"
        for c, g in r[r.objective == "breadth"].groupby("c"):
            g = g.copy(); g["kf"] = np.where(g.feasible, g.k / g.m, 1.0)
            K = g.pivot_table(index=["target", "model"], columns="rule", values="kf"); G = g.pivot_table(index=["target", "model"], columns="rule", values="gap0")
            for rule in MEDT + ["zmean"] + (["mean"] if name == "m39" else []):
                use = (G[[ref, rule]] > 0).all(axis=1)
                k = K[use]; diff = (k[rule] - k[ref]).values
                fams = [fam[i[1]] for i in k.index]
                off = np.argsort(-b["official"], kind="stable"); lead = [b["names"][off[0]] if b["names"].index(i[1]) != off[0] else b["names"][off[1]] for i in k.index]
                est = cluster_mean_ci(diff, [fams, lead], nboot=NB, seed=seed)
                share = float((diff > 1e-12).mean()) if len(diff) else np.nan
                detail.append(dict(R="R1", board=BOARD[name], rule=rule, reference=ref, c=c, b_sigma=float(g.b_sigma.iloc[0]), n_targets=len(diff), share_more_breadth=share,
                                   mean_diff_kfrac=est[0], ci_lo=est[1], ci_hi=est[2], n_clusters=est[3], infeasible_counted_as_1=True, mode=mode))
    return detail
