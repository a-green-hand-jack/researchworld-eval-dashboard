"""E9 (secondary): injection budgets of target-only vs unrestricted injection, next to the removal / relabelling budgets.
Claims: the E2 claim set of the dataset (top-1, top-k, adjacent pairs, --pairs random pairs), taken from results/e2/<dataset>__remove.csv
(supported and unsupported); z, p_boot, k*_remove from there, k*_flip from results/e2/<dataset>__flip.csv.
Writes results/e9/<dataset>.csv"""
import argparse, os, time
import numpy as np, pandas as pd
from fliplib import bt, claims, registry, meta, inject

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--pairs", type=int, default=60)
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--out", default="results/e9")
ap.add_argument("--e2", default="results/e2")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
v = registry.get(a.dataset)
d, C, M = v.design()
n = int(C.sum())
tag = a.dataset.replace(":", "_")
rm = pd.read_csv(f"{a.e2}/{tag}__remove.csv", keep_default_na=False, na_values=[""])
fl = pd.read_csv(f"{a.e2}/{tag}__flip.csv", keep_default_na=False, na_values=[""])
key = ["type", "k", "A", "B"]
rm = rm.merge(fl[key + ["kstar"]].rename(columns={"kstar": "kstar_flip"}), on=key)
rng = np.random.default_rng(a.seed)
pi = np.where(rm.type == "pair")[0]
keep = np.ones(len(rm), bool); keep[pi] = False; keep[rng.permutation(pi)[:a.pairs]] = True
rm = rm[keep]
rows, t0 = [], time.time()
for _, r in rm.iterrows():
    c = r[["type", "A", "B", "k", "rankA", "rankB"]].to_dict()
    c["A"], c["B"], c["k"] = int(c["A"]), int(c["B"]), int(c["k"])
    cl = claims.make_claim(c)
    row = dict(dataset=a.dataset, type=r.type, k=r.k, A=r.A, B=r.B, nameA=r.nameA, nameB=r.nameB, n=n, z=r.z, p_boot=r.p_boot,
               kstar_remove=r.kstar, kstar_flip=r.kstar_flip, lam=a.lam, rev=meta.rev(), snapshot=meta.snapshot(C))
    for kind in ("any", "target", "h2h"):
        if kind == "h2h" and r.type not in ("adj", "pair"):
            row["k_inject_h2h"] = np.nan; row["verified_h2h"] = np.nan
            continue
        k, x = inject.greedy_inject(d, C, a.lam, cl, kind)
        row[f"k_inject_{kind}"] = k
        row[f"verified_{kind}"] = bool(inject.verify_inject(d, C, a.lam, cl, x)) if x is not None else np.nan
    rows.append(row)
    if len(rows) % 20 == 0:
        print(a.dataset, len(rows), f"{time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv(f"{a.out}/{tag}.csv", index=False)
print("done", time.time() - t0)
