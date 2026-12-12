"""Post hoc secondary metrics and budget-adequacy table (added AFTER core-sweep aggregates had been printed; see RULE_CHANGES.md).
Writes results/derived/extra.csv, cstar.csv, runsplit.csv.   Usage: python code/an_extra.py"""
import os, sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_lib import *

OUT = os.path.join(RES, "derived")
cells = pd.read_csv(os.path.join(OUT, "cells.csv"))


def ordered_match(phi, k=3):
    """per-instance fraction of run pairs whose top-k lists agree in identity AND order"""
    order = np.argsort(-np.abs(phi), axis=-1, kind="stable")[..., :k]
    N, R, _ = order.shape
    iu = np.triu_indices(R, 1)
    eq = (order[:, iu[0], :] == order[:, iu[1], :]).all(-1)
    return eq.mean(1)


def sign_top3(phi):
    """per-instance fraction of run pairs whose signs agree on the features that are in BOTH runs' top-3 sets"""
    N, R, d = phi.shape
    M = topk_mask(phi, 3)
    iu = np.triu_indices(R, 1)
    both = M[:, iu[0]] & M[:, iu[1]]
    same = np.sign(phi[:, iu[0]]) == np.sign(phi[:, iu[1]])
    num = (both & same).sum(-1); den = both.sum(-1)
    return (num / np.maximum(den, 1)).mean(1)


def rel_pair(phi):
    N, R, d = phi.shape
    iu = np.triu_indices(R, 1)
    diff = np.linalg.norm(phi[:, iu[0]] - phi[:, iu[1]], axis=-1)
    nrm = (np.linalg.norm(phi[:, iu[0]], axis=-1) + np.linalg.norm(phi[:, iu[1]], axis=-1)) / 2
    return (diff / nrm).mean(1)


def main():
    rows, rs = [], []
    for _, c in cells[cells.exp.isin(["kern", "perm", "lev", "kauto"])].iterrows():
        r = load_runs(c.exp, c.ds, c.model, int(c.ms), int(c.c), c["mode"], int(c.B))
        phi = r["phi"]
        om, sg, rl = ordered_match(phi), sign_top3(phi), rel_pair(phi)
        o3 = pair_overlap(phi, 3)
        rows.append(dict(exp=c.exp, ds=c.ds, model=c.model, c=c.c, exhaustive=c.exhaustive, ordered3=om.mean(),
                         ordered3_lo=boot_ci(om)[1], ordered3_hi=boot_ci(om)[2], sign3=sg.mean(), relpair=rl.mean(),
                         frac_O3_lt1=(o3 < 1 - 1e-9).mean(), min_O3=o3.min()))
        if phi.shape[1] >= 10 and not c.exhaustive:
            a, b = pair_overlap(phi[:, :5], 3).mean(), pair_overlap(phi[:, 5:], 3).mean()
            rs.append(dict(exp=c.exp, ds=c.ds, model=c.model, c=c.c, first5=a, last5=b, diff=a - b))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "extra.csv"), index=False)
    pd.DataFrame(rs).to_csv(os.path.join(OUT, "runsplit.csv"), index=False)
    # smallest budget at which the cell is adequate (lower CI >= T) and stays adequate for all larger c
    out = []
    for (exp, ds, kind), g in cells[cells.exp.isin(["kern", "perm", "lev"])].groupby(["exp", "ds", "model"]):
        g = g.sort_values("c")
        rec = dict(exp=exp, ds=ds, model=kind, d=int(g.d.iloc[0]))
        for T, nm in [(0.8, "80"), (0.9, "90"), (0.95, "95")]:
            ok = ((g.O3_lo >= T) | g.exhaustive).values
            cs = None
            for i in range(len(g)):
                if ok[i:].all():
                    cs = int(g.c.iloc[i]); rows_cs = g.rows_mean.iloc[i]; break
            rec[f"cstar{nm}"] = cs
            rec[f"rows_cstar{nm}"] = rows_cs if cs is not None else np.nan
            rec[f"M_cstar{nm}"] = cs * (2 * rec["d"] + 1) if cs is not None else np.nan
        out.append(rec)
    pd.DataFrame(out).to_csv(os.path.join(OUT, "cstar.csv"), index=False)
    print("extra done")


if __name__ == "__main__":
    main()
