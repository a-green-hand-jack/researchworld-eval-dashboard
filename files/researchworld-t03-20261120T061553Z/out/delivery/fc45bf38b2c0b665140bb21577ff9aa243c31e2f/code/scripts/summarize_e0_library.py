"""Summary of the library-vs-re-implementation check (results/e0_library_<cell>.csv -> results/e0_library_summary.csv).
Per cell and arm: mean r1/r3/r5, F3 (share of instances with r3>=0.9), bias share, for the library and the re-implementation,
the paired per-instance difference of r3 (library - re-implementation) with a bootstrap interval over instances, and the value
of the R=20 grid (tidy file, same cell, shipped budget) for the same instances."""
import glob, sys; sys.path.insert(0, __file__.rsplit("/scripts", 1)[0])
import numpy as np, pandas as pd
R = "/hutian/repo/results"
rng = np.random.default_rng(0)
rows = []
for f in sorted(glob.glob(f"{R}/e0_library_*_s0.csv")):
    df = pd.read_csv(f); cell = df.cell.iloc[0]
    tidy = pd.read_csv(f"{R}/tidy_{cell}_R20.csv", usecols=["inst", "arm", "budget", "k", "r"])
    for arm, g in df.groupby("arm"):
        w = g.pivot(index="inst", columns="impl", values="r3").dropna()
        n = len(w)
        t = tidy[(tidy.arm == arm) & (tidy.budget == "x1") & (tidy.k == 3) & tidy.inst.isin(w.index)].set_index("inst").r.reindex(w.index)
        diff = (w["library"] - w["reimpl"]).to_numpy()
        bs = [diff[rng.integers(0, n, n)].mean() for _ in range(2000)]
        row = dict(cell=cell, arm=arm, n_inst=n, R=int(g.R.iloc[0]), N=int(g.N.iloc[0]))
        for impl in ("library", "reimpl"):
            h = g[g.impl == impl].set_index("inst").loc[w.index]
            for k in (1, 3, 5): row[f"mean_r{k}_{impl}"] = h[f"r{k}"].mean()
            row[f"F3_{impl}"] = (h.r3 >= 0.9).mean()
            row[f"meanok3_{impl}"] = h.mean_ok3.mean()
            row[f"rel_bias_{impl}"] = h.rel_bias.mean()
            row[f"nonzero_{impl}"] = h.nonzero_mean.mean()
        row["mean_r3_grid_R20"] = t.mean(); row["F3_grid_R20"] = (t >= 0.9).mean()
        row["diff_r3"] = diff.mean(); row["diff_lo"], row["diff_hi"] = np.percentile(bs, [2.5, 97.5])
        row["instance_corr_r3"] = float(np.corrcoef(w["library"], w["reimpl"])[0, 1]) if w.library.std() > 0 and w.reimpl.std() > 0 else np.nan
        row["sec_per_run_library"] = g[g.impl == "library"].sec_per_run.mean()
        rows.append(row)
pd.DataFrame(rows).to_csv(f"{R}/e0_library_summary.csv", index=False)
print(pd.DataFrame(rows).round(3).T.to_string())
