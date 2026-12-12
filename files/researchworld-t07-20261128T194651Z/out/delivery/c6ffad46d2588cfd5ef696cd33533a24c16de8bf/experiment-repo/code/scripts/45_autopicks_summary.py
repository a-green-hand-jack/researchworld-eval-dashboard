"""Summary of what the `auto` predictor picks (from 19_auto_picks.py csv files): share of draws per class, and per hyper-parameter.
  python -I code/scripts/45_autopicks_summary.py CSV_DIR OUT_DIR
Writes OUT_DIR/autopicks_by_cell.csv (class share per benchmark, protocol, n; mean best cross-fit MSE of each class) and
OUT_DIR/autopicks_hyper.csv (share of draws per class x hyper-parameter per protocol, n)."""
import sys, glob, os
import pandas as pd
d, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{d}/*.csv"))], ignore_index=True)
df["is_lowrank"] = (df.cls == "lowrank").astype(float)
c = df.groupby(["benchmark", "protocol", "n"]).agg(draws=("draw", "size"), share_lowrank=("is_lowrank", "mean"),
                                                    mean_mse_ridge=("mse_ridge", "mean"), mean_mse_lowrank=("mse_lowrank", "mean")).reset_index()
c.to_csv(f"{out}/autopicks_by_cell.csv", index=False)
df["hyper"] = df.apply(lambda r: f"ridge alpha={r.ridge_alpha:g}" if r.cls == "ridge" else f"lowrank k={int(r.lr_k)} lambda={r.lr_lambda:g}", axis=1)
h = df.groupby(["protocol", "n", "hyper"]).size().rename("draws").reset_index()
h["share"] = h.draws / h.groupby(["protocol", "n"]).draws.transform("sum")
h.to_csv(f"{out}/autopicks_hyper.csv", index=False)
print(c.groupby(["protocol", "n"]).share_lowrank.mean().unstack())
