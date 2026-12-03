"""R1 verdicts by cap level in one table.  Usage: analyze_r1_table.py SUMMARY_DIR   (reads r1_verdicts.csv from analyze_r1.py).
Rows: board x mode x rule (median, min, plural, borda, copeland; reference = median breadth of the mean family).  Columns per cap level (B0 = median B* of the mean family,
8 x B0, free caps): share of targets where the rule needs strictly more breadth, the share where the rule is feasible at all, the share where the reference is feasible, and the verdict."""
import sys, numpy as np, pandas as pd
sd = sys.argv[1]; V = pd.read_csv(f"{sd}/r1_verdicts.csv"); V = V[V.ref == "mean_family_median"]
lab = {1.0: "B0", 8.0: "8xB0", np.inf: "free"}; V = V[V.mult.isin(lab)].copy(); V["level"] = V.mult.map(lab)
cols = ["share_more", "share_more_lo", "share_more_hi", "feasible_rule", "feasible_ref", "n", "verdict"]
W = V.pivot_table(index=["board", "mode", "rule", "B0"], columns="level", values=cols, aggfunc="first")
W.columns = [f"{a}_{b}" for a, b in W.columns]; W = W.reset_index()
order = [c for l in ("B0", "8xB0", "free") for c in (f"share_more_{l}", f"share_more_lo_{l}", f"share_more_hi_{l}", f"feasible_rule_{l}", f"feasible_ref_{l}", f"n_{l}", f"verdict_{l}") if c in W]
W = W[["board", "mode", "rule", "B0"] + order]; W.to_csv(f"{sd}/r1_verdicts_by_B.csv", index=False)
with pd.option_context("display.width", 250, "display.max_columns", 40): print(W[["board", "mode", "rule", "B0"] + [c for c in order if c.startswith(("share_more_B0", "share_more_8", "share_more_free", "verdict", "feasible_rule"))]].round(2).to_string())
