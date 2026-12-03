"""Pilot -> equivalence margin (pre-registered rule, results/prereg.md).  Writes results/margin.md."""
import sys
import numpy as np, pandas as pd

d = pd.read_csv("results/q3_pilot_boards.csv")
d = d[np.isfinite(d.tau_naive_rem) & (d.tau_naive_rem > 0)]
d["lt"] = np.log(d.tau_naive_rem)
yb = d.groupby(["dataset", "board"]).lt.mean().reset_index()
g = yb.groupby("dataset").lt.agg(["count", "mean", "std"])
print(g)
dsets = ["NBA", "ArenaM30"]
pooled = float(np.sqrt(np.mean([g.loc[k, "std"] ** 2 for k in dsets])))
margin = max(0.2, pooled)
n_test = {"NBA": 36, "ArenaM30": 14}
hw = 1.96 * float(np.sqrt(sum(g.loc[k, "std"] ** 2 / n_test[k] for k in dsets)))
with open("results/margin.md", "w") as f:
    f.write("# Equivalence margin (set from the pilot; fixed before the test run)\n\n")
    f.write(f"Pilot boards: {dict(g['count'])} (NBA seasons 1947-1979; Arena-55k half A, M30 chunks of 1230 votes).\n\n")
    f.write("Board summary = mean over F2 conclusions (r<=10) of log tau (removal, naive-bootstrap z).\n\n")
    f.write(g.round(4).to_string() + "\n\n")
    f.write(f"Pooled within-design SD of board summary: {pooled:.4f}\n\n")
    f.write(f"margin = max(0.2, pooled SD) = **{margin:.4f}** (log units; exp(+-margin) = x{np.exp(margin):.3f})\n\n")
    f.write(f"Expected 95% CI half-width at the test sample (36 NBA, 14 Arena-M30 boards) = {hw:.4f}; ")
    f.write("reachable (half-width < margin)" if hw < margin else "NOT reachable: the verdict 'no difference' cannot be reached unless the true effect is ~0 and the sample is luckier than the pilot; 'undecided' is the likely outcome")
    f.write("\n")
import json
json.dump(dict(margin=margin, pooled_sd=pooled, halfwidth_expected=hw, pilot_n={k: int(v) for k, v in g["count"].items()}), open("results/margin.json", "w"))
print(open("results/margin.md").read())
