"""H6e check (pre-registration rev. 12): data-only extrapolation validation on the H6b cells. Read-only on the runs.

Usage: python3 scripts/h6e_check.py H6E_DIR H6B_DIR [CSV_PATH]

H6E_DIR holds h6e_GRAPH.csv.gz (run_h6e.py) for the ten degree graphs of GRAPHS; H6B_DIR the H6b rows of the same graphs;
with CSV_PATH the cell table of (2) is also written there. Printed: (1) the range-1 estimate against H6b's est_r1 on every
replication; (2) the cells, by mechanism and p, with the score S, the bias and the bias-dominated share; (3) Spearman
correlations across the cells, with the paired bootstrap of rho(S) - rho(L) against |bias|; (4) the flags at the 95th
percentile of the linear cells, with precision and recall for S and for the leverage baseline L; (5) by mechanism.
"""

import sys
import zlib

import numpy as np
import pandas as pd
from scipy import stats

from h6b_check import GRAPHS, KEY  # noqa: E402
from h9_check import CELL, MECH_ORDER  # noqa: E402

FLAG_QUANTILE = 0.95
BOOT = 2000


def cells(h):
    """One row per cell: bias, SD, RMSE of est_r1, the score S = |mean score|, undefined share, leverage baseline."""
    rows = []
    for (graph, mech, p), g in h.groupby(CELL):
        err = g.est_r1 - g.truth
        sd = g.est_r1.std(ddof=1)
        bias = err.mean()
        rows.append({"graph": graph, "mech": mech, "p": p, "reps": len(g), "bias": bias,
                     "bias_mcse": err.std(ddof=1) / np.sqrt(len(g)), "sd": sd, "rmse": np.sqrt((err ** 2).mean()),
                     "S": abs(g.score[g.defined].mean()), "undefined": 1 - g.defined.mean(),
                     "bias_dom": abs(bias) >= sd, "L": (1 + g.dbar.iloc[0]) / (p * (1 - p))})
    return pd.DataFrame(rows)


def rho(x, y):
    return stats.spearmanr(x, y).correlation


def main(h6e_dir, h6b_dir, csv_path=None):
    h = pd.concat([pd.read_csv(f"{h6e_dir}/h6e_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    m = h.merge(b[KEY + ["est_r1"]], on=KEY, suffixes=("", "_h6b"), validate="one_to_one")
    gap = (m.est_r1 - m.est_r1_h6b).abs()
    # H6b stores est_r1 to six significant digits, so the tolerance is half a unit of the sixth digit of each value
    tol = 0.5 * 10.0 ** (np.floor(np.log10(m.est_r1_h6b.abs())) - 5)
    within = gap <= tol * (1 + 1e-6)
    print("(1) range-1 estimate against H6b (the draws and seeds are the same)")
    print(f"    replications matched: {len(m)} of {len(h)}; max |est_r1 - H6b| {gap.max():.1e}; "
          f"within the stored precision on {int(within.sum())} of {len(m)}; "
          f"check {'PASS' if within.all() else 'FAIL'}")

    c = cells(h)
    if csv_path:
        c.to_csv(csv_path, index=False, float_format="%.6g")
    print(f"\n(2) {len(c)} cells ({len(GRAPHS)} graphs x {len(MECH_ORDER)} mechanisms x p); undefined share over all "
          f"replications: {1 - h.defined.mean():.4f}")
    print(f"{'mech':<13}{'p':>5}{'median S':>10}{'median |bias|':>15}{'bias-dom':>10}{'undef':>8}")
    for (mech, p), g in c.groupby(["mech", "p"]):
        print(f"{mech:<13}{p:>5}{g.S.median():>10.3f}{g.bias.abs().median():>15.3f}"
              f"{int(g.bias_dom.sum()):>5}/{len(g)}{g.undefined.mean():>8.3f}")

    print("\n(3) Spearman across the cells (|bias| is the actual error; S the score; L the leverage baseline)")
    a = np.abs(c.bias).values
    print(f"    rho(S, |bias|) = {rho(c.S, a):.3f}; rho(L, |bias|) = {rho(c.L, a):.3f}; "
          f"rho(S, RMSE) = {rho(c.S, c.rmse):.3f}; rho(L, RMSE) = {rho(c.L, c.rmse):.3f}")
    rng = np.random.default_rng(zlib.crc32(b"h6e"))
    diffs = []
    for _ in range(BOOT):
        i = rng.integers(0, len(c), len(c))
        diffs.append(rho(c.S.values[i], a[i]) - rho(c.L.values[i], a[i]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    print(f"    rho(S) - rho(L) with |bias|: {rho(c.S, a) - rho(c.L, a):.3f}, 95% paired bootstrap [{lo:.3f}, {hi:.3f}] "
          f"({BOOT} draws over cells); the score beats leverage: {'yes' if lo > 0 else 'no'}")

    print("\n(4) flags at the 95th percentile of the linear cells (the null of the working model)")
    lin = c[c.mech == "linear"]
    cs = lin.S.quantile(FLAG_QUANTILE)
    cl = lin.L.quantile(FLAG_QUANTILE)
    print(f"    threshold for S: {cs:.4f}; threshold for L: {cl:.1f}")
    for name, flag in (("S", c.S > cs), ("L", c.L > cl)):
        prec = c.bias_dom[flag].mean() if flag.any() else float("nan")
        rec = flag[c.bias_dom].mean()
        print(f"    {name}: flagged {int(flag.sum())} of {len(c)} cells; precision {prec:.3f}; recall {rec:.3f}")
    print(f"    bias-dominated cells: {int(c.bias_dom.sum())} of {len(c)}")

    print("\n(5) by mechanism: bias-dominated cells, cells flagged by S, mean of S over the cells")
    for mech in MECH_ORDER:
        g = c[c.mech == mech]
        print(f"    {mech:<13} bias-dominated {int(g.bias_dom.sum()):>3}/{len(g)}; flagged by S {int((g.S > cs).sum()):>3}; "
              f"mean S {g.S.mean():.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
