"""H11 (Brief rev. 6): the identified set of the GATE from Bernoulli(p) data, and SE(c_hat) against the measured sd(c_hat).

Data identify the exposure response h on the observed support [a, b] (here p +- 3 s, clipped to [0, 1], s the design sd of g; the empirical support
[min g, max g] is reported for the n sweep).  tau = direct + h(1) - h(0), so the set of tau compatible with the data is the set of continuations
of h to [0, a] and [b, 1] in the declared class.  Sharp half-widths (tight: the extremal continuations are in the class):
  |h''| <= M          M [(1-b)^2 + a^2] / 2
  concave, |h''| <= M M [(1-b)^2 + a^2] / 4       (one-sided: half of the two-sided set)
  |h'| <= K           K [(1-b) + a]
  0 <= h' <= K        K [(1-b) + a] / 2
Writes results/tables/H11_sets.csv (per response shape and degree; widths in units of the scale), H11_n.csv (empirical support vs n) and
H11_se_curv.csv (SE(c_hat) / sd(c_hat) by Z and n_eff terciles, share inside the registered 10% band)."""
import numpy as np
import pandas as pd
from netsim.outcomes import Mech, shape_map
from analysis.a7c_checks import SHAPES

OUT = "results/tables"


def h_of(shape):
    sh = SHAPES[shape]
    m = Mech(**sh)
    return lambda g: (1 - m.kappa) * g + m.kappa * shape_map(g, m) if m.kappa > 0 else g * np.ones_like(g)


def sup_derivs(h):
    g = np.linspace(0, 1, 40001)
    y = h(g)
    d1 = np.gradient(y, g)
    d2 = np.diff(y, 2) / (g[1] - g[0]) ** 2
    return float(np.abs(d1).max()), float(np.abs(d2).max()), float(d1.min()), float(d2.max())


def sets(p=0.5, scale=2.0):
    rows = []
    for shape in ("concave", "convex", "sig_in", "sig_out"):
        h = h_of(shape)
        K, M, dmin, d2max = sup_derivs(h)
        for d in (5, 10, 20, 40, 80):
            s = np.sqrt(p * (1 - p) / d)
            g_emp = np.random.default_rng(d).binomial(d, p, 5000) / d       # empirical support of 5000 units (neighbour counts ~ Bin(d, p))
            for kind, (a, b) in (("p+-3s", (max(p - 3 * s, 0.0), min(p + 3 * s, 1.0))), ("empirical n=5000", (g_emp.min(), g_emp.max()))):
                # the continuation centre: tangent extrapolation of the identified h from the two edges (the midpoint of the M-class set)
                e = 1e-6
                d1b = (h(np.array(b + e)) - h(np.array(b - e))) / (2 * e) if b < 1 else 0.0
                d1a = (h(np.array(a + e)) - h(np.array(a - e))) / (2 * e) if a > 0 else 0.0
                centre = (h(np.array(b)) + d1b * (1 - b)) - (h(np.array(a)) - d1a * a)
                truth = h(np.array(1.0)) - h(np.array(0.0))
                w_M = M * ((1 - b) ** 2 + a ** 2) / 2
                rows.append(dict(shape=shape, d=d, p=p, support=kind, a=a, b=b, gap_lo=a, gap_hi=1 - b, sup_h1=K, sup_h2=M,
                                 half_M=w_M / scale, half_onesided=w_M / 2 / scale, half_lip=K * ((1 - b) + a) / scale,
                                 half_mono=K * ((1 - b) + a) / 2 / scale, centre=float(centre) / scale, truth=float(truth) / scale,
                                 truth_in_M_set=bool(abs(truth - centre) <= w_M + 1e-9), tangent_error=float(truth - centre) / scale,
                                 gap_M_share=float(abs(truth - centre) / w_M) if w_M > 0 else np.nan))
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/H11_sets.csv", index=False)
    return t


def n_sweep(d=20, p=0.5, seeds=20):
    """empirical exposure support in ER-like data: g_i = Bin(d, p)/d for n units (neighbour treatments independent across units is an
    approximation of the realised graph; the support depends on n only through the extreme quantiles)."""
    rng = np.random.default_rng(11)
    h = h_of("concave")
    K, M, _, _ = sup_derivs(h)
    rows = []
    for n in (1000, 2000, 5000, 10000, 20000, 50000, 200000):
        for sd in range(seeds):
            g = rng.binomial(d, p, n) / d
            a, b = g.min(), g.max()
            s = np.sqrt(p * (1 - p) / d)
            rows.append(dict(n=n, a=a, b=b, half_M_emp=M * ((1 - b) ** 2 + a ** 2) / 2 / 2.0,
                             half_M_3s=M * ((1 - min(p + 3 * s, 1)) ** 2 + max(p - 3 * s, 0) ** 2) / 2 / 2.0))
    t = pd.DataFrame(rows).groupby("n").mean().reset_index()
    t.to_csv(f"{OUT}/H11_n.csv", index=False)
    return t


def se_curv():
    c = pd.read_csv(f"{OUT}/E7_checks_se_curv.csv")
    c = c[(c.sd_within_graph > 1e-8) & (c["shape"] != "linear")].copy()      # linear: zero residual at sigma=0, both sides are float noise
    c["Z_bin"] = pd.qcut(c.Z, 3, labels=["Z low", "Z mid", "Z high"])
    c["neff_bin"] = pd.qcut(c.neff, 3, labels=["neff low", "neff mid", "neff high"])
    rows = []
    for by in ("Z_bin", "neff_bin", "shape"):
        for k, s in c.groupby(by, observed=True):
            rows.append(dict(by=by, level=str(k), cells=len(s), ratio_median=s.ratio_se_over_sd_within.median(), ratio_q25=s.ratio_se_over_sd_within.quantile(.25),
                             ratio_q75=s.ratio_se_over_sd_within.quantile(.75), within_10pct=float(((s.ratio_se_over_sd_within - 1).abs() <= 0.10).mean()),
                             Z_mean=s.Z.mean(), neff_mean=s.neff.mean()))
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/H11_se_curv.csv", index=False)
    return t


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    t = sets()
    print(t[t.d.isin([5, 20, 80])].round(3).to_string())
    print(n_sweep().round(4).to_string())
    print(se_curv().round(3).to_string())
