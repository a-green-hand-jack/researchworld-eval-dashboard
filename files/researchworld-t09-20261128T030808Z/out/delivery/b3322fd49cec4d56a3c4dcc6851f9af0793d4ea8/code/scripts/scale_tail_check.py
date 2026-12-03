"""Cluster-scale tails and failures (H5, Brief rev. 11): P(|error| > c), the 0.9 and 0.99 quantiles of |error| and the
undefined share, by graph, achieved cluster count K and estimator, from the raw rows (no new runs).

Usage: python3 scripts/scale_tail_check.py RESULTS_DIR GRAPHS_DIR [CSV_PATH] > RESULTS_DIR/scale_tail_check.txt
With CSV_PATH, the main table is also written there in long form (one row per graph, scale and method), each statistic
with its standard error: binomial for the shares (over the six mechanisms' draws, combined as the mean), a bootstrap over
replications (200 draws) for the quantiles.
Reads RESULTS_DIR/scale/*.csv.gz (run_grid.py --suite scale), GRAPHS_DIR/scale_clusters.json (the achieved cluster count
K of each clustering) and the graph and cluster labels in GRAPHS_DIR for d_eff (analyze.py's graph_design_stats).
Errors are in units of |tau| + |gamma| of their own mechanism and cell. Each statistic is computed two ways: undefined
draws (a cluster draw with an empty arm, so the fit is not defined) counted as failures in the "fail" column, where
an undefined draw exceeds every threshold and sits at the top of every quantile; and excluded in the "excl" column,
where the statistic is over defined draws only. Thresholds c = 0.5 and c = 2 are fixed before the rows were read.
Each entry is the mean over the six mechanisms.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import graph_design_stats  # noqa: E402

SCALES = ["s5", "s20", "s50", "s200", "s500"]
METHODS = ["REG-A", "REG-O"]
THRESHOLDS = (0.5, 2.0)
QUANTILES = (0.9, 0.99)
BOOT_B = 200
BOOT_SEED = 5


def load_scale(results_dir):
    frames = [pd.read_csv(f) for f in sorted((Path(results_dir) / "scale").glob("*.csv.gz"))]
    df = pd.concat(frames, ignore_index=True)
    df = df[df.method.isin(METHODS)].copy()
    df["unit"] = df.truth.abs() + df.gamma.abs()
    defined = np.isfinite(df.est)
    # Normalised absolute error; an undefined draw is +inf so it exceeds every threshold and tops every quantile.
    df["nerr"] = np.where(defined, (df.est - df.truth).abs() / df.unit, np.inf)
    return df


def binom_se(p, n):
    """Binomial standard error of a share over n draws."""
    return np.sqrt(p * (1 - p) / n) if n else np.nan


def boot_quantile_se(x, q, rng):
    """Bootstrap standard error of the q quantile over the replications (BOOT_B resamples, inverted_cdf values)."""
    if len(x) < 2:
        return np.nan
    draws = rng.choice(x, size=(BOOT_B, len(x)), replace=True)
    return np.quantile(draws, q, axis=1, method="inverted_cdf").std(ddof=1)


def cell_stats(err, rng):
    """Statistics of one cell's normalised errors (inf = undefined draw), fail-counted and excluded versions, each with
    its standard error."""
    err = np.asarray(err, dtype=float)
    defined = err[np.isfinite(err)]
    undef = 1.0 - len(defined) / len(err)
    out, se = {"undef": undef}, {"undef": binom_se(undef, len(err))}
    for c in THRESHOLDS:
        for k, sample in (("fail", err), ("excl", defined)):
            out[f"P>{c:g} {k}"] = np.mean(sample > c) if len(sample) else np.nan
            se[f"P>{c:g} {k}"] = binom_se(out[f"P>{c:g} {k}"], len(sample))
    for q in QUANTILES:
        for k, sample in (("fail", err), ("excl", defined)):
            # inverted_cdf returns an observed value, so an inf is never interpolated into a finite quantile.
            out[f"q{q:g} {k}"] = np.quantile(sample, q, method="inverted_cdf") if len(sample) else np.nan
            se[f"q{q:g} {k}"] = boot_quantile_se(sample, q, rng)
    return out, se


def write_long_csv(stats, idx, csv_path):
    """The main table in long form: one row per graph, scale and method, each statistic beside its standard error."""
    names = ["undef"] + [f"P>{c:g} {k}" for c in THRESHOLDS for k in ("fail", "excl")] \
        + [f"q{q:g} {k}" for q in QUANTILES for k in ("fail", "excl")]
    parts = []
    for m in METHODS:
        table = stats[stats.method == m].set_index(["graph", "cluster_set"]).reindex(idx).reset_index()
        part = pd.DataFrame({"graph": table.graph, "scale": table.cluster_set, "method": m, "K_ach": table.K,
                             "d_eff": table.d_eff, "all_one_arm": table["2^(1-K)"]})
        for name in names:
            col = name.replace(">", "_gt").replace(" ", "_")
            part[col] = table[name]
            part[f"{col}_se"] = table[f"{name}_se"]
        parts.append(part)
    pd.concat(parts, ignore_index=True).to_csv(csv_path, index=False, float_format="%.6g")


def main(results_dir, graphs_dir, csv_path=None):
    df = load_scale(results_dir)
    clusters = json.loads((Path(graphs_dir) / "scale_clusters.json").read_text())
    graphs = sorted(df.graph.unique())
    rng = np.random.default_rng(BOOT_SEED)

    stats, worst = [], []
    for (g, s, m), part in df.groupby(["graph", "cluster_set", "method"]):
        cells = [cell_stats(e.to_numpy(), rng) for _, e in part.groupby("mech").nerr]
        per_mech = pd.DataFrame([v for v, _ in cells])
        per_se = pd.DataFrame([e for _, e in cells])
        row = per_mech.mean().to_dict()
        # The six mechanisms use separate draws, so the mean over them has the root of the summed squared errors / 6.
        row.update({f"{k}_se": np.sqrt((per_se[k] ** 2).sum()) / len(per_se) for k in per_se})
        row.update(graph=g, cluster_set=s, method=m)
        stats.append(row)
        # The worst mechanism, for the tails that one mechanism can carry on its own.
        worst.append(dict(graph=g, cluster_set=s, method=m, **{f"max {k}": per_mech[k].max()
                                                               for k in per_mech.columns if "excl" in k}))
    stats, worst = pd.DataFrame(stats), pd.DataFrame(worst)
    d_eff = pd.DataFrame([dict(graph=g, cluster_set=s, d_eff=graph_design_stats(graphs_dir, g, "cluster", s)["d_eff"])
                          for g in graphs for s in SCALES])
    stats = stats.merge(d_eff, on=["graph", "cluster_set"])
    stats["K"] = [clusters[f"{g}_{s}"]["clusters"] for g, s in zip(stats.graph, stats.cluster_set)]
    # Share of draws with every cluster in one arm: 2 * 0.5^K, the share an empty arm alone would produce.
    stats["2^(1-K)"] = 2.0 ** (1 - stats.K)

    cols = ["undef", "2^(1-K)"] + [f"P>{c:g} {k}" for c in THRESHOLDS for k in ("fail", "excl")] \
        + [f"q{q:g} {k}" for q in QUANTILES for k in ("fail", "excl")]
    print("H5 tails: cluster-scale sweep, cluster design (p = 0.5, gamma = 1, sigma = 1), from the raw rows.")
    print("Errors in units of |tau| + |gamma| per mechanism; each entry is the mean over the six mechanisms.")
    print("fail = undefined draws counted as failures; excl = undefined draws excluded. K = achieved cluster count;")
    print("2^(1-K) = share of draws with all clusters in one arm (analytic, p = 0.5); d_eff = 1 / (rho + (1 - rho) / d).")
    print("Rows run from the finest scale (most clusters) to the coarsest.\n")

    idx = pd.MultiIndex.from_product([graphs, SCALES], names=["graph", "cluster_set"])
    for m in METHODS:
        table = stats[stats.method == m].set_index(["graph", "cluster_set"]).reindex(idx)
        print(f"## {m}")
        print(table[["K", "d_eff"] + cols].round(3).to_string())
        print()
    if csv_path:
        write_long_csv(stats, idx, csv_path)

    print("## Worst mechanism: the largest excluded tail statistic over the six mechanisms")
    worst_tab = worst.set_index(["method", "graph", "cluster_set"]).reindex(
        pd.MultiIndex.from_product([METHODS, graphs, SCALES], names=["method", "graph", "cluster_set"]))
    print(worst_tab[["max P>0.5 excl", "max P>2 excl", "max q0.9 excl", "max q0.99 excl"]].round(3).to_string())
    print()

    print("## K at the largest and smallest value of each statistic across the five scales (mean over mechanisms)")
    for m in METHODS:
        for g in graphs:
            part = stats[(stats.method == m) & (stats.graph == g)].set_index("cluster_set").reindex(SCALES)
            notes = []
            for col in ["undef", "P>2 fail", "P>2 excl", "q0.99 fail", "q0.99 excl"]:
                vals = part[col].to_numpy(dtype=float)
                if np.isnan(vals).any():
                    notes.append(f"{col}: not defined")
                    continue
                notes.append(f"{col}: max at K={int(part.K.iloc[int(np.argmax(vals))])}, "
                             f"min at K={int(part.K.iloc[int(np.argmin(vals))])}")
            print(f"{m:6s} {g:10s} " + "; ".join(notes))


if __name__ == "__main__":
    main(*sys.argv[1:4])
