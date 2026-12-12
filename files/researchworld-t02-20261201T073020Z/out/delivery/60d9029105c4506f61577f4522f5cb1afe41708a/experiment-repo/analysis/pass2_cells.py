"""Pass-2 cell selection, frozen rule of prereg/PREREG.md section 1 (Seeds): every real-label cell whose Pass-1 P(D) is in [0.1, 0.9],
or that neighbours (+-1 width step or +-1 n step, same prime/arm) a cell with P(D) in (0.1, 0.9).  P(D) = mean of D95_theta10 over the 6 pass-1 seeds.
usage: python -m analysis.pass2_cells --runs tables/runs.csv --phase main1 --out results/main1/pass2_cells.json"""
import argparse, json
import numpy as np, pandas as pd

def select(r):
    r = r[(r.label == "real")] if "label" in r and (r.label == "real").any() else r
    P = r.groupby(["d_model", "n_train"]).D95_theta10.agg(["mean", "size"]).reset_index()
    ds = sorted(P.d_model.unique()); ns = sorted(P.n_train.unique())
    pm = {(a, b): m for a, b, m in zip(P.d_model, P.n_train, P["mean"])}
    def inner(c): return c in pm and 0.1 < pm[c] < 0.9
    sel = {}
    for (d, n), m in pm.items():
        i, j = ds.index(d), ns.index(n)
        nb = [(ds[i + a], ns[j + b]) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= i + a < len(ds) and 0 <= j + b < len(ns)]
        why = "own P in [0.1,0.9]" if 0.1 <= m <= 0.9 else ("neighbour of interior cell" if any(inner(c) for c in nb) else None)
        if why: sel[(d, n)] = dict(d_model=int(d), n_train=int(n), P_D=float(m), reason=why)
    return list(sel.values())

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--phase", default="main1"); ap.add_argument("--p", type=int, default=53)
    ap.add_argument("--out", required=True); a = ap.parse_args()
    r = pd.read_csv(a.runs); r = r[(r.phase == a.phase) & (r.p == a.p) & (r.parametrization == "standard")]
    print(r.label.unique() if "label" in r else "")
    cells = select(r)
    json.dump(dict(rule="PREREG.md s1 seeds", phase=a.phase, p=a.p, n_cells=len(cells), seeds_added=[3006, 3007, 3008, 3009], cells=sorted(cells, key=lambda c: (c["d_model"], c["n_train"]))), open(a.out, "w"), indent=1)
    print(len(cells), "cells")
