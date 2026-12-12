"""Margin curve m(k): the smallest margin m at which the 90% group-bootstrap CI of the paired
contrast S6+P5 vs S0+P5 on the common target set lies inside [-m, m], i.e. m(k) = max(|lo90|, |hi90|).
A restatement of ct_contrast.csv (no new run). Reported in points and in floor units
(unit = 4 x delta_floor = the mean per-benchmark floor of the rows, not the pooled RMSE floor), with the pre-registered
delta and delta_floor of the same rows beside it. 'random matches' at margin M holds iff m(k) < M (up to the
strict inequality of the verdict rule).

Usage: python 48_margin_curve.py <out_csv> <label>=<ct_contrast.csv> [...]
"""
import sys
import pandas as pd

out = sys.argv[1]
rows = []
for arg in sys.argv[2:]:
    label, path = arg.split("=", 1)
    d = pd.read_csv(path)
    d = d[(d.rule == "S6") & (d.inf == "P5") & (d.ref == "S0+P5")].copy()
    d["matrix"] = label
    d["m_pts"] = d[["lo90", "hi90"]].abs().max(axis=1)
    d["floor_pts"] = 4 * d["delta_floor"]
    d["m_floor_units"] = d["m_pts"] / d["floor_pts"]
    d["m_below_delta"] = (d["m_pts"] < d["delta"]).where(d["delta"] > 0)  # OLB: gap-based delta is 0, no value
    d["m_below_delta_floor"] = d["m_pts"] < d["delta_floor"]
    rows.append(d[["matrix", "split", "subset", "k", "n_models", "n_groups", "gain_mean", "lo90", "hi90",
                   "m_pts", "m_floor_units", "delta", "delta_floor", "floor_pts",
                   "m_below_delta", "m_below_delta_floor", "verdict", "verdict_floor"]])
r = pd.concat(rows).sort_values(["matrix", "split", "subset", "k"])
r.to_csv(out, index=False, float_format="%.4f")
p = r[r.subset == "fixed"]
for (m, s), g in p.groupby(["matrix", "split"]):
    ks = g.sort_values("k")
    print(m, s, "n=%d" % ks.n_models.iloc[0],
          "first k with m<delta_floor:", ks[ks.m_below_delta_floor].k.min(),
          "| first k with m<delta:", ks[ks.m_below_delta == True].k.min(),
          "| m(k) =", ", ".join("%s:%.2f" % (k, v) for k, v in zip(ks.k, ks.m_pts)))
