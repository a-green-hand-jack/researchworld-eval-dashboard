"""Search quality on the tiny synthetic BT instances where exhaustive search gives the exact minimum.
usage: validation_summary.py  (reads results/validation_synthetic.csv; writes results/validation_summary.csv)
Per arm and over all arms: cases with an exact value, share where greedy / local search equal it, and where the LP-relaxation
lower estimate (rounded up) equals it, falls below it, or exceeds it."""
import pandas as pd

R = "/hutian/repo/results"
v = pd.read_csv(f"{R}/validation_synthetic.csv")
e = v[v.source.str.contains("exhaustive") & (v.exact_found == True)]
rows = []
for arm, g in list(e.groupby("arm")) + [("all", e)]:
    d = g.lp_lower_int - g.exact
    rows.append(dict(arm=arm, cases=len(g), greedy_equal=int((g.greedy == g.exact).sum()), local_search_equal=int((g.ls == g.exact).sum()),
                     lp_int_equal=int((d == 0).sum()), lp_int_below=int((d < 0).sum()), lp_int_above=int((d > 0).sum()),
                     max_abs_miss_greedy=float((g.greedy - g.exact).abs().max()), max_abs_miss_lp=float(d.abs().max())))
pd.DataFrame(rows).to_csv(f"{R}/validation_summary.csv", index=False)
print(pd.DataFrame(rows).to_string())
