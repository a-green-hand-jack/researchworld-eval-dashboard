"""Bias of REG-L against the design saturation p (story-repo, F1c): measured bias, exact design projection, and the tangent form
h'(p) - (h(1) - h(0)) of the true exposure response, at fixed n=5000, d=20 and curvature kappa=.8 (E1p, plus the p=.5 cells of E1n).
Reads results/tables/E1_cells.csv; writes results/tables/E1p_bias_vs_p.csv (bias in units of the scale)."""
import numpy as np
import pandas as pd
from netsim.outcomes import Mech, shape_map

OUT = "results/tables"


def h_fun(m: Mech):
    return lambda g: (1 - m.kappa) * g + m.kappa * shape_map(g, m) if m.kappa > 0 else g


def tangent_bias(m: Mech, p: float) -> float:
    h = h_fun(m)
    e = 1e-5
    return float(m.gamma * ((h(p + e) - h(p - e)) / (2 * e) - (h(1.0) - h(0.0))))


def main():
    c = pd.read_csv(f"{OUT}/E1_cells.csv")
    c = c[(c.est == "L") & (c.d_ == 20) & (c.n_ == 5000) & (c.tag.isin(["E1p", "E1n", "E1d"]))].drop_duplicates(["mech_name", "p_"])
    mechs = {"nl_s0": Mech(kappa=0.8, sigma=0.0), "nl_s1": Mech(kappa=0.8, sigma=1.0), "lin_s1": Mech(kappa=0.0, sigma=1.0)}
    rows = []
    for _, r in c[c.mech_name.isin(mechs)].iterrows():
        m = mechs[r.mech_name]
        rows.append(dict(mech=r.mech_name, p=r.p_, bias=r.bias / r.scale, bias_lo=r.bias_lo / r.scale, bias_hi=r.bias_hi / r.scale,
                         projection=r.proj_bias / r.scale, projection_lo=r.proj_bias_lo / r.scale, projection_hi=r.proj_bias_hi / r.scale,
                         tangent=tangent_bias(m, r.p_) / r.scale, sd=r.sd / r.scale, Lpop=r.Lpop))
    t = pd.DataFrame(rows).sort_values(["mech", "p"])
    t["tangent_minus_projection"] = t.tangent - t.projection
    t.to_csv(f"{OUT}/E1p_bias_vs_p.csv", index=False)
    return t


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print(main().round(4).to_string())
