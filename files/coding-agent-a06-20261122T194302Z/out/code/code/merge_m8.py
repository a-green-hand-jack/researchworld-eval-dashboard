"""Append the post-hoc M8 rows (light runs, results/tables_m8) to results/tables/methods.csv; also write synth_summary.csv."""
import pandas as pd
T, T8 = "/work/results/tables", "/work/results/tables_m8"
m = pd.read_csv(f"{T}/methods.csv"); m = m[m.method != "m8"]
m8 = pd.read_csv(f"{T8}/methods.csv"); m8 = m8[m8.method == "m8"]
pd.concat([m, m8]).sort_values(["world", "proc", "m", "n", "method"]).to_csv(f"{T}/methods.csv", index=False)
mm = pd.read_csv(f"{T}/methods.csv"); mm[mm.world.str.startswith("synth") & (mm["proc"] == "grid")].to_csv(f"{T}/synth_summary.csv", index=False)
# also copy the M3/M0/M1 light-run values for M8 comparison (paired within light run)
m8all = pd.read_csv(f"{T8}/methods.csv"); m8all[m8all.method.isin(["m0", "m1_0.5", "m3", "m8"])].to_csv(f"{T}/methods_m8run.csv", index=False)
print(len(mm), "rows")
