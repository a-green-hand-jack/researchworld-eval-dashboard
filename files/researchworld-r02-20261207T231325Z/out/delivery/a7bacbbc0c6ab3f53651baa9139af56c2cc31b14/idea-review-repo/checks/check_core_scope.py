"""Audit choice and extreme-value diagnostic from the producer's core tables.

Usage: python checks/check_core_scope.py /path/to/experiment-repo/results-core
Requires NumPy, pandas/pyarrow and SciPy. No simulation or held-out data access
beyond the published reduced confirmation artifacts.
"""

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import kl_div
from scipy.stats import binom, t


FAR = "D10-P03-N1599-FAR"
OVERLAP = "D10-P03-N1599-OVERLAP"


def select(data, cell, endpoint, methods):
    sub = data.loc[data.cell.eq(cell) & data.endpoint.eq(endpoint) & data.method.isin(methods)]
    panel = sub.pivot(index="block", columns="method", values="point")
    assert set(panel.columns) == set(methods)
    assert not panel.isna().any().any()
    return panel


def mean_interval(x, alpha):
    m = x.mean()
    half = t.ppf(1 - alpha / 2, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x))
    return np.array([m, m - half, m + half])


def kl_lower_for_signed_mean(x, alpha):
    assert np.all((x >= -1) & (x <= 1))
    z = (1 + x.mean()) / 2
    m = brentq(lambda m: len(x) * (kl_div(z, m) + kl_div(1 - z, 1 - m)) - math.log(1 / alpha),
              1e-12, z)
    return 2 * m - 1


def main(path):
    data = pd.read_parquet(path / "block_metrics.parquet")
    data = data.loc[data.phase.eq("confirm") & data.dataset.eq("synthetic")]
    est = pd.read_csv(path / "estimates.csv", keep_default_na=False)
    choice = est.loc[est.family.eq("C-CHOICE")]
    assert choice.groupby("cell").size().to_dict() == {FAR: 8, OVERLAP: 14}
    for row in choice.itertuples():
        methods = [row.method, row.reference] if row.reference else [row.method]
        panel = select(data, row.cell, row.endpoint, methods)
        x = panel[row.method] - panel[row.reference] if row.reference else panel[row.method]
        assert len(x) == int(row.n_used) == (1280 if row.cell == FAR else 768)
        np.testing.assert_allclose(mean_interval(x, .05 / 22),
                                   [float(row.point), float(row.lower), float(row.upper)], atol=1e-12, rtol=0)
    for cell, n in ((FAR, 1280), (OVERLAP, 768)):
        rows = data.loc[data.cell.eq(cell) & data.method.isin(["HX-S", "HX-F", "HX-P"])]
        cols = ["numerator", "denominator"]
        coarse = rows.loc[rows.endpoint.eq("C_B")].set_index(["block", "method"])[cols].sort_index()
        sizes = rows.loc[rows.endpoint.isin([f"C_k{k}" for k in range(1, 10)])]
        fine = sizes.groupby(["block", "method"])[cols].sum().sort_index()
        pd.testing.assert_frame_equal(coarse, fine)
        assert len(coarse) == 3 * n
    print("All 22 Choice t intervals and exact-k count aggregation reconciled.")

    cut = pd.read_parquet(path / "cutoffs.parquet")
    cut = cut.loc[cut.phase.eq("confirm") & cut.cell.eq(OVERLAP)
                  & ((cut.method.eq("HX-P") & cut.key.eq("pool"))
                     | (cut.method.eq("HX-S") & cut.key.eq("1")))]
    assert len(cut) == 1536 and not cut.overflow.any()
    thresholds = cut.pivot(index="block", columns="method", values="q")
    qsign = np.sign(thresholds["HX-S"] - thresholds["HX-P"])
    dks = []
    for k in range(1, 10):
        panel = select(data, OVERLAP, f"C_k{k}", ["HX-S", "HX-P"])
        pd.testing.assert_index_equal(panel.index, qsign.index)
        delta = panel["HX-S"] - panel["HX-P"]
        assert ((delta == 0) | (np.sign(delta) == qsign)).all()
        dks.append(delta)
    print("OVERLAP sign decomposition: n blocks, contributions summed over all 768 blocks")
    for sign, label in ((-1, "lower"), (0, "same"), (1, "higher")):
        pick = qsign == sign
        print(f"  S cutoff {label}: {pick.sum()}, "
              f"k1 {dks[0][pick].sum() / len(qsign):+.8f}, k2 {dks[1][pick].sum() / len(qsign):+.8f}")

    blind = "D10-P03-N099-FAR"
    panel = select(data, blind, "V_B", ["HX-B", "HX-P"])
    d = panel["HX-B"] - panel["HX-P"]
    print(f"BLIND among {len(d)} independent blocks: mean {d.mean():.9f}; min {d.min():.9f}; "
          f"n where observed difference >= .99: {(d >= .99).sum()}")
    print(f"BLIND bounded one-sided sensitivity (tail .0125): lower {kl_lower_for_signed_mean(d, .0125):.9f}")
    cover = select(data, "D10-P03-N399-FAR", "C_B", ["HX-P"])["HX-P"]
    assert not cover.any()
    print(f"All-zero pooled C_B in {len(cover)} blocks: 95% one-sided zero-event upper {1-.05**(1/len(cover)):.9f}")
    p = .03 / 9
    n = next(n for n in range(1, 10001) if binom.cdf(8, n, p) <= .05)
    print(f"If calibrating a single exact-k stratum under rare D10: p={p:.8f}, "
          f"theoretical overflow at N1599={binom.cdf(8, 1599, p):.9f}, min N for <=5% overflow={n}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("core", type=Path)
    main(ap.parse_args().core)
