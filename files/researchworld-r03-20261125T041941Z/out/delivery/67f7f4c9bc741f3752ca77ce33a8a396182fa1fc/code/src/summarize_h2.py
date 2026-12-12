"""H2 transfer / E8 summary: Aout vs random, vs greedy_reg, and adaptive vs static, per imputer, from contrasts_all."""
import pandas as pd
c = pd.read_csv("results/figtab/contrasts_all.csv")
KS = [3, 5, 10, 20]
rows = []
keep = ["C1_design_vs_random", "C1b_vs_greedy_reg", "C5_adapt_vs_Aout", "C5_adapt_vs_random",
        "C5_adapt_local_vs_Aout", "C5_adapt_local_vs_random"]
x = c[c.contrast.isin(keep) & c.k.isin(KS)].copy()
x = x[x.contrast.str.startswith("C5") | x.a.str.startswith("Aout|")]
x["imp"] = x.a.str.split("|").str[1]
x["selector_a"] = x.a.str.split("|").str[0]
x["selector_b"] = x.b.str.split("|").str[0]
out = x[["board", "split", "contrast", "imp", "selector_a", "selector_b", "k", "diff", "lo", "hi", "n_fam", "n_rows"]]
out = out.sort_values(["contrast", "board", "split", "imp", "k"])
out.to_csv("results/tables/h2_transfer.csv", index=False)
print(len(out))
