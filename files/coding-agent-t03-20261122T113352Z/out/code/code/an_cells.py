"""Per-cell statistics -> results/derived/cells.csv and results/derived/inst.pkl (per-instance arrays).
Usage: python code/an_cells.py"""
import os, sys, pickle, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_lib import *

OUT = os.path.join(RES, "derived")
os.makedirs(OUT, exist_ok=True)
C_ALL = [1, 2, 4, 8, 16, 32, 64]


def cell_keys():
    keys = []
    for ds in DATASETS:
        for kind in MODELS:
            for exp in ["kern", "perm", "lev"]:
                for c in C_ALL:
                    keys.append((exp, ds, kind, 0, c, "fixed", 100))
            for exp in ["kauto", "kauto_nol1"]:
                keys.append((exp, ds, kind, 0, 0, "fixed", 100))
            for mode in ["fixed", "redraw"]:
                for B in [10, 50, 100, 200]:
                    if not (mode == "fixed" and B == 100):
                        keys.append(("bg", ds, kind, 0, 16, mode, B))
            for ms in [1, 2, 3]:
                keys.append(("refit", ds, kind, ms, 16, "fixed", 100))
    return keys


def main():
    rows, inst = [], {}
    refs = {}
    for key in cell_keys():
        exp, ds, kind, ms, c, mode, B = key
        r = load_runs(exp, ds, kind, ms, c, mode, B)
        if r is None:
            continue
        N = r["phi"].shape[0]
        if (ds, kind) not in refs:
            refs[(ds, kind)] = load_ref(ds, kind)
        ref = refs[(ds, kind)]
        phi = r["phi"]
        d = phi.shape[-1]
        s = {f"O{k}": pair_overlap(phi, k) for k in (1, 3, 5)}
        s["D2"] = rms_pair(phi)
        s["spear"] = spearman_pairs(phi)
        s["rbo"] = rbo_pairs(phi)
        s["nog3"] = nogueira(phi, 3)
        s["blow"] = (np.abs(phi).max(-1) > 1.0).mean(1)  # |phi_j|<=1 for probability-valued games: anything larger is numerical garbage
        if ref is not None and len(ref["ref"]) == N and not (exp in ("refit",)):
            s["accO3"] = ref_overlap(phi, ref["ref"], 3)
            s["relerr"] = rel_err(phi, ref["ref"])
        inst[key] = s
        o3, lo, hi = boot_ci(s["O3"])
        det = r["exhaustive"]
        row = dict(exp=exp, ds=ds, model=kind, ms=ms, c=c, mode=mode, B=B, d=d, N=N, R=phi.shape[1],
                   M_nom=r["M_nom"], exhaustive=det, rows_mean=r["rows"].mean(), secs_mean=r["secs"].mean(),
                   O3=o3, O3_lo=lo, O3_hi=hi, O1=s["O1"].mean(), O5=s["O5"].mean(),
                   frac_unrel=(s["O3"] < 2 / 3 - 1e-9).mean(), chance3=3 / d,
                   D=float(np.sqrt(s["D2"].mean())), spear=s["spear"].mean(), rbo=s["rbo"].mean(),
                   nog3=s["nog3"].mean(), frac_blowup=s["blow"].mean(), verdict=verdict(lo, hi, 0.9, det),
                   verdict80=verdict(lo, hi, 0.8, det), verdict95=verdict(lo, hi, 0.95, det))
        if "accO3" in s:
            row.update(accO3=s["accO3"].mean(), relerr=s["relerr"].mean(), ref_kind=ref["kind"],
                       ref_se_rel=float(np.mean(np.linalg.norm(ref["perm_se"], axis=1) / np.linalg.norm(ref["perm"], axis=1))))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "cells.csv"), index=False)
    pickle.dump(inst, open(os.path.join(OUT, "inst.pkl"), "wb"))
    print(len(df), "cells ->", os.path.join(OUT, "cells.csv"))


if __name__ == "__main__":
    main()
