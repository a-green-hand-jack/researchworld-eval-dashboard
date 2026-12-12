"""Robustness check of the real-arm optimism Delta against the truth definition. Compares, per (gen, proc, n, K), Delta with truth = complement of the
search set (tables/real_*_delta.csv; primary) and with truth = a fixed 300-question block (tables/realtb_*_delta.csv). The fixed block is easier than the pool
on average, so its Delta has a level offset that is already present at K = 1 (no selection); the offset-corrected value Delta_tb(K) - Delta_tb(K=1, same gen/proc/n)
should reproduce the complement-truth Delta if the selection effect does not depend on the truth definition.
Reading (explained, checked against results/real/pool_matrix.npz): (i) D: Delta_comp(K=1) is not 0 (leakage of the demo reservoir, 0.049 at n=30 falling to 0.005 at n=300),
and the offset subtraction removes that leakage from the tb value too, so diff_vs_complement(D) ~= -Delta_comp(D, K=1) at every K and n. (ii) Tf: a config's accuracy deviation
between the search pool and the fixed block correlates with its search-pool accuracy (Tf 0.40, D 0.83, Ti 0.19, P 0.17), so the winner of a search has a larger-than-average deviation
(top Tf config: +0.004 vs mean -0.022); the K=1 offset cannot remove that, which gives the positive Tf difference. Ti and P agree within ~0.005. The tb tables are therefore
a fixed-block conditional quantity (what the E6 decisions use), not a second estimate of the marginal Delta.
Intervals: independent-replication normal interval (MC only; the K=1 and K cells use independent splits).
Usage: tb_check.py OUT.csv TABLEDIR"""
import sys, numpy as np, pandas as pd
out, td = sys.argv[1:3]
rows = []
for t in ["rs", "shg", "e5"]:
    a = pd.read_csv(f"{td}/real_{t}_delta.csv"); b = pd.read_csv(f"{td}/realtb_{t}_delta.csv")
    for c in (a, b): c["params"] = c["params"].fillna("{}")
    k = ["gen", "proc", "params", "n", "K"]
    m = a.merge(b, on=k, suffixes=("_comp", "_tb"))
    sd = lambda d, s: (d[f"delta_mc_hi{s}"] - d[f"delta_mc_lo{s}"]) / 3.92
    m["se_comp"] = sd(m, "_comp"); m["se_tb"] = sd(m, "_tb")
    ref = b[b.proc == "rs"][b.K == 1] if t == "rs" else None
    r1 = pd.read_csv(f"{td}/realtb_rs_delta.csv"); r1 = r1[(r1.proc == "rs") & (r1.K == 1)][["gen", "n", "delta_mean", "delta_mc_lo", "delta_mc_hi"]]
    r1["off_se"] = (r1.delta_mc_hi - r1.delta_mc_lo) / 3.92; r1 = r1.rename(columns={"delta_mean": "offset_tb_K1"})[["gen", "n", "offset_tb_K1", "off_se"]]
    m = m.merge(r1, on=["gen", "n"])
    m["delta_tb_offset_corrected"] = m.delta_mean_tb - m.offset_tb_K1
    se = np.sqrt(m.se_tb ** 2 + m.off_se ** 2)
    m["corr_mc_lo"] = m.delta_tb_offset_corrected - 1.96 * se; m["corr_mc_hi"] = m.delta_tb_offset_corrected + 1.96 * se
    m["diff_vs_complement"] = m.delta_tb_offset_corrected - m.delta_mean_comp
    m["diff_se"] = np.sqrt(se ** 2 + m.se_comp ** 2)
    m["grid"] = t
    rows.append(m[["grid"] + k + ["delta_mean_comp", "delta_mean_tb", "offset_tb_K1", "delta_tb_offset_corrected", "corr_mc_lo", "corr_mc_hi", "diff_vs_complement", "diff_se"]])
d = pd.concat(rows); d.to_csv(out, index=False)
x = d[d.K > 1]; print("cells", len(d), "| mean |diff|", round(x.diff_vs_complement.abs().mean(), 4), "| share |diff| < 2 se", round((x.diff_vs_complement.abs() < 2 * x.diff_se).mean(), 3))
