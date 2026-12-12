"""Merge the per-rung parts of the common-target S7 / S6 / S0 synthetic study (`38_synth_adaptive.py` with SA_COMMON=1, one job per rung) into `results/synth/synth_adaptive.csv` (+ `_raw.csv`), same columns as the script's own output.
usage: python 43_merge_adaptive.py <parts_dir> <out_csv>"""
import sys, glob, numpy as np, pandas as pd
parts, out = sys.argv[1], sys.argv[2]
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(parts + "/*_raw.csv"))], ignore_index=True)
t = df.groupby(["level", "k"]).agg(mse_S0=("mse_S0", "mean"), mse_S6=("mse_S6", "mean"), mse_S7=("mse_S7", "mean"), gain_S6_over_S7=("gain_S6_over_S7", "mean"),
                                  gain_se=("gain_S6_over_S7", lambda x: x.std(ddof=1) / np.sqrt(len(x))), n_seeds=("seed", "nunique")).reset_index()
t["n_test"] = int(df.n_test.iloc[0])
# paired seed-level gain of S6 over S0 as well: S0 - S6 (positive = design better), mean and se
g = (df.mse_S0 - df.mse_S6).groupby([df.level, df.k]).agg(["mean", lambda x: x.std(ddof=1) / np.sqrt(len(x))]); g.columns = ["gain_S6_over_S0", "gain_S6_over_S0_se"]
t = t.merge(g.reset_index(), on=["level", "k"]); t.to_csv(out, index=False); df.to_csv(out.replace(".csv", "_raw.csv"), index=False); print(t.round(3).to_string())
