"""Same-target floor: for every k, the leave-one-benchmark-out error of the factor model (all other N-1 benchmarks revealed)
averaged over exactly the benchmarks the Aout design leaves unrevealed at that k, row by row (the target set of the curves).
Inputs per board/split: results/raw/<name>_floorcells.npz (run_floor.py) and <name>.preds.npz (Aout|S|k masks, run_experiment.py).
Output: <name>_floorsame.records.parquet, records with sel='floor_same', imp='fa' (read by analyze.py like any other selector).
python3 src/floor_same.py [--glob 'results/raw/*__z_floorcells.npz']
"""
import argparse, glob, os
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--glob", default="results/raw/*__z_floorcells.npz")
a = ap.parse_args()
for cp in sorted(glob.glob(a.glob)):
    base = cp.replace("_floorcells.npz", "")
    c = np.load(cp)
    z = np.load(base + ".preds.npz", allow_pickle=True)
    fr = pd.read_parquet(base + "_floor.records.parquet")
    fl = fr[["fold", "row", "fam"]].drop_duplicates()
    # the all-N floor records were written before native errors were kept: fill nat_sse from the cells (idempotent)
    nat = pd.DataFrame(dict(fold=c["fold"], row=c["row"], nat_new=c["enat"].sum(1).astype(float)))
    fr = fr.drop(columns=[x for x in ["nat_new"] if x in fr.columns]).merge(nat, on=["fold", "row"], how="left")
    fr["nat_sse"] = fr.nat_new
    fr.drop(columns="nat_new").to_parquet(base + "_floor.records.parquet")
    assert (z["rows"] == c["row"]).all(), base
    fam = pd.DataFrame(dict(fold=c["fold"], row=c["row"])).merge(fl, on=["fold", "row"], how="left").fam.values
    assert not pd.isna(fam).any()
    recs = []
    for key in z.files:
        if not key.startswith("Aout|S|"):
            continue
        k = int(key.split("|")[2])
        T = ~z[key]                                     # n x N: unrevealed benchmarks at k (the curves' targets)
        recs.append(pd.DataFrame(dict(fold=c["fold"], row=c["row"], fam=fam, sel="floor_same", imp="fa", k=k,
                                      sse=(c["e"] * T).sum(1).astype(float), sse0=(c["e0"] * T).sum(1).astype(float), nt=T.sum(1).astype(float),
                                      nat_sse=(c["enat"] * T).sum(1).astype(float), pv=np.nan, draw=0)))
    pd.concat(recs, ignore_index=True).to_parquet(base + "_floorsame.records.parquet")
    print(base, len(recs), "ks", flush=True)
