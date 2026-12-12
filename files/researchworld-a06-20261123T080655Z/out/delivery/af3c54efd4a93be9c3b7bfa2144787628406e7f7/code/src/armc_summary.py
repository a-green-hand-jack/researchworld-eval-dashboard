"""Arm C summary: reported vs fresh gain over c0 per proposer, and paired differences between proposers (same search set D
per replication index). The gain over c0 is used because c0 is in every pool: the O/W offset cancels.
  python armc_summary.py --dir results --out results"""
import argparse, glob, numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{a.dir}/armc_*_reps.parquet"))])
d = d.rename(columns={"world": "proposer"})
d["gain_rep"] = d.S - d.S_c0                  # reported gain over the default config on the search questions
d["gain_fresh"] = d.theta - d.theta_c0        # fresh gain on oracle questions
d["inflation"] = d.gain_rep - d.gain_fresh
d["sel_c0"] = (d.cfg == 0).astype(float)
for k in ["R0", "R1", "R3b"]:
    d[k + "_err_gain"] = d["D" + k + "_est"] - d.gain_fresh   # error of each reporter's estimate of the gain over c0
    d[k + "_cov_gain"] = ((d["D" + k + "_lo"] <= d.gain_fresh) & (d.gain_fresh <= d["D" + k + "_hi"])).astype(float)
cols = ["S", "theta", "gain_rep", "gain_fresh", "inflation", "sel_c0", "R0_err_gain", "R1_err_gain", "R3b_err_gain",
        "R0_cov_gain", "R1_cov_gain", "R3b_cov_gain"]
rows = []
for p, g in d.groupby("proposer"):
    r = dict(proposer=p, reps=len(g), n_s=int(g.n.iloc[0]), T=int(g.K.iloc[0]))
    for c in cols:
        r[c] = g[c].mean(); r[c + "_se"] = g[c].std(ddof=1) / np.sqrt(len(g))
    rows.append(r)
pd.DataFrame(rows).to_csv(f"{a.out}/armc_summary.csv", index=False)
piv = d.pivot(index="rep", columns="proposer", values="inflation")
rows = []
for x, y in [("fb", "blind"), ("leak", "blind"), ("leak", "fb")]:
    if x in piv and y in piv:
        z = (piv[x] - piv[y]).dropna()
        rows.append(dict(a=x, b=y, reps=len(z), diff_inflation=z.mean(), se=z.std(ddof=1) / np.sqrt(len(z)) if len(z) > 1 else np.nan))
pd.DataFrame(rows).to_csv(f"{a.out}/armc_paired.csv", index=False)
print(pd.read_csv(f"{a.out}/armc_summary.csv").round(4).T); print(pd.read_csv(f"{a.out}/armc_paired.csv").round(4))
