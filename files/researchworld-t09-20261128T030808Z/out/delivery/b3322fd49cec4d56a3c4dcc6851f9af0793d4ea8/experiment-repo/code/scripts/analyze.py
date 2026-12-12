"""Aggregate replications into one row per cell and method, with Monte Carlo standard errors; list cells not run.

Usage: python3 scripts/analyze.py RESULTS_DIR GRAPHS_DIR
Reads RESULTS_DIR/<suite>/*.csv.gz (every suite directory except RAW_SUITES) and writes RESULTS_DIR/cells.csv and
RESULTS_DIR/status.csv.
Coverage uses the HC1 standard error (se_hc), the cluster bootstrap (se_boot, first replications only), the network HAC
(se_hac, REG-A and REG-L) or the model-based bootstrap (se_mb, REG-A), 1.96 for 95% and 1.645 for 90%; Wilson
half-widths give the Monte Carlo error of each coverage. Paired differences are squared-error differences on the same
draws against DM (and against strict HT for HT and HAJ rows); negative favours the method.
Cluster sets (the cluster-scale sweep) are a cell key; the base clustering is cluster_set "base".
"""

import sys
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import estimators  # noqa: E402
from gate_sim.study import QS  # noqa: E402
from run_grid import SUITES, VARIANCE_SUITES, cell_label, cell_seed  # noqa: E402

CELL_KEYS = ["suite", "graph", "n", "design", "sigma", "mech", "p", "gamma", "cluster_set"]
Z = {"95": 1.96, "90": 1.645}
HAC_METHODS = ("REG-A", "REG-L")
MIN_EXPOSED = 20  # the declared HT rule: expected exposed units per arm (preregistration, Bernoulli design)
# Rev. 7 bootstrap rows (one per replication and variant, not per method): read by richer_check.py, not here.
# Rev. 8 to 10 rows (H6b, i-CV, H6c, H9): one row per replication, not per method; read by their check scripts, not here.
RAW_SUITES = {"richer", "h6b", "icv", "h6c", "h9"}


def wilson_halfwidth(k, n, z=1.96):
    """Half-width of the Wilson interval for a proportion k / n."""
    if n == 0:
        return np.nan
    phat = k / n
    denom = 1 + z ** 2 / n
    return z * np.sqrt(phat * (1 - phat) / n + z ** 2 / (4 * n ** 2)) / denom


@lru_cache(maxsize=None)
def graph_design_stats(graphs_dir, graph, design, cluster_set="base"):
    """Mean degree, the harmonic-mean degree d_h = 1 / mean_i(1 / d_i) (the collapse variable of collapse_check.py),
    within-cluster neighbour share, the effective degree d_eff = 1 / (rho + (1 - rho) / d), the achieved cluster count
    K_ach (distinct labels of the cell's cluster set), the mean two-step neighbourhood size and n_eff = n / that size
    (the effective number of independent units under 2-hop dependence). rho and d_eff use the cluster labels of the
    cell's cluster set."""
    A = sp.load_npz(f"{graphs_dir}/{graph}_A.npz").tocsr()
    clusters_file = "clusters" if cluster_set == "base" else f"clusters_{cluster_set}"
    labels = np.load(f"{graphs_dir}/{graph}_{clusters_file}.npy")
    deg = np.asarray(A.sum(axis=1)).ravel()
    coo = A.tocoo()
    same = labels[coo.row] == labels[coo.col]
    rho = same.sum() / len(coo.row) if design == "cluster" else 0.0
    d = deg.mean()
    two_hop = estimators.two_hop_kernel(A).sum() / A.shape[0]
    return dict(d_mean=d, d_h=1 / np.mean(1 / deg), rho_within=rho, d_eff=1 / (rho + (1 - rho) / d),
                K_ach=len(np.unique(labels)), two_hop_mean=two_hop, n_eff=A.shape[0] / two_hop)


@lru_cache(maxsize=None)
def declared_ht_q(graphs_dir, graph, p):
    """The declared rule for the HT exposure threshold (preregistration): the largest q on the grid QS whose expected
    number of exposed units, sum_i pi_i, is at least 20 in both arms. It uses the graph and p only, never the outcomes.
    NaN if no q on the grid qualifies."""
    net = SimpleNamespace(A=sp.load_npz(f"{graphs_dir}/{graph}_A.npz").tocsr())
    for q in sorted(QS, reverse=True):
        _, _, pi1, pi0 = estimators.exposure_events(net, p, q)
        if pi1.sum() >= MIN_EXPOSED and pi0.sum() >= MIN_EXPOSED:
            return q
    return np.nan


def leverage_predictions(d_eff, n, p, sigma):
    """iid-leverage standard errors under the Bernoulli design: pooled L = 1/(p(1-p)) + (Z0+Z1)^2 and per arm."""
    s = np.sqrt(p * (1 - p) / d_eff)
    Z1, Z0 = (1 - p) / s, p / s
    pooled = sigma * np.sqrt((1 / (p * (1 - p)) + (Z0 + Z1) ** 2) / n)
    per_arm = sigma * np.sqrt((1 + Z1 ** 2) / (n * p) + (1 + Z0 ** 2) / (n * (1 - p)))
    return dict(pred_sd_iid_pooled=pooled, pred_sd_iid_per_arm=per_arm, Z0=Z0, Z1=Z1)


def _interval_metrics(m, err, se, tag, levels):
    """Coverage and mean width of normal intervals est +- z * se, for the replications where se is finite."""
    has = np.isfinite(se)
    if not has.any():
        return
    k = int(has.sum())
    for lev in levels:
        z = Z[lev]
        cov_k = int((np.abs(err[has]) <= z * se[has]).sum())
        m[f"coverage{lev}{tag}"] = cov_k / k
        m[f"coverage{lev}{tag}_mcse"] = wilson_halfwidth(cov_k, k, z)
    width = 2 * Z["95"] * se[has]
    m["n_hc" if tag == "" else f"n{tag}"] = k
    m[f"ci_width95{tag}"] = width.mean()
    m[f"ci_width95{tag}_mcse"] = width.std(ddof=1) / np.sqrt(k) if k > 1 else np.nan
    rms = np.sqrt(np.mean(se[has] ** 2))
    m[f"se{tag}_rms"] = rms
    # Delta method on the mean of se^2: the Monte Carlo error of the root.
    m[f"se{tag}_rms_mcse"] = (se[has] ** 2).std(ddof=1) / (2 * rms * np.sqrt(k)) if k > 1 and rms > 0 else np.nan


def summarize_method(g, tau, method, variance):
    """Metrics for one (cell, method) group; NaN estimates (undefined) are excluded and counted."""
    est = g["est"].to_numpy(dtype=float)
    valid = np.isfinite(est)
    err = est[valid] - tau
    n = len(err)
    m = {"n_rep": len(est), "n_valid": n, "tau": tau}
    if n == 0:
        return m
    m.update({
        "bias": err.mean(),
        "bias_mcse": err.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan,
        "sd": err.std(ddof=1) if n > 1 else np.nan,
        "sd_mcse": err.std(ddof=1) / np.sqrt(2 * (n - 1)) if n > 1 else np.nan,
    })
    rmse = np.sqrt(np.mean(err ** 2))
    sq = err ** 2
    m.update({"rmse": rmse,
              "rmse_mcse": (sq.std(ddof=1) / np.sqrt(n)) / (2 * rmse) if n > 1 and rmse > 0 else np.nan})
    se = g["se_hc"].to_numpy(dtype=float)[valid]
    _interval_metrics(m, err, se, "", ("95", "90"))
    if "se_rms" in m:
        m["se_hc_rms"] = m.pop("se_rms")
        m["se_hc_rms_mcse"] = m.pop("se_rms_mcse")
    sb = g["se_boot"].to_numpy(dtype=float)[valid]
    _interval_metrics(m, err, sb, "_boot", ("95",))
    # The network HAC and the model-based bootstrap exist only in the variance suites (and only for REG-A / REG-L).
    if variance and method in HAC_METHODS:
        sh = g["se_hac"].to_numpy(dtype=float)[valid]
        _interval_metrics(m, err, sh, "_hac", ("95",))
        m["n_hac_missing"] = int(np.sum(~np.isfinite(sh)))
    if variance:
        sm = g["se_mb"].to_numpy(dtype=float)[valid]
        _interval_metrics(m, err, sm, "_mb", ("95",))
    return m


def paired(df, tau, method, ref):
    """Same-draw difference of squared errors, method minus reference, with its standard error."""
    a = df[df.method == method].set_index("rep")["est"]
    b = df[df.method == ref].set_index("rep")["est"]
    both = pd.concat([a, b], axis=1, keys=["m", "r"]).dropna()
    if len(both) < 2:
        return np.nan, np.nan
    d = (both.m - tau) ** 2 - (both.r - tau) ** 2
    return d.mean(), d.std(ddof=1) / np.sqrt(len(d))


def cells_for(df, graphs_dir):
    rows = []
    for key, cell in df.groupby(CELL_KEYS):
        cell_info = dict(zip(CELL_KEYS, key))
        tau = cell["truth"].iloc[0]
        gamma = cell_info["gamma"]
        stats = graph_design_stats(graphs_dir, cell_info["graph"], cell_info["design"], cell_info["cluster_set"])
        lev = leverage_predictions(stats["d_eff"], cell_info["n"], cell_info["p"], cell_info["sigma"])
        seed = cell_seed(cell_label(cell_info["graph"], cell_info["mech"], cell_info["p"], gamma,
                                    cell_info["design"], cell_info["sigma"], cell_info["cluster_set"]))
        methods = set(cell.method.unique())
        # The declared HT threshold of the cell, from its graph and p (exposure rows exist for the Bernoulli design only).
        ht_rule_q = (declared_ht_q(graphs_dir, cell_info["graph"], cell_info["p"]) if cell_info["design"] == "bernoulli"
                     else np.nan)
        for method, g in cell.groupby("method"):
            row = {**cell_info, "method": method, **stats, "seed": seed, "scale": abs(tau) + abs(gamma),
                   "ht_rule_q": ht_rule_q}
            row.update(summarize_method(g, tau, method, cell_info["suite"] in VARIANCE_SUITES))
            row["nrmse"] = row.get("rmse", np.nan) / row["scale"]
            row["pred_sd_iid"] = (lev["pred_sd_iid_per_arm"] if method == "REG-A" else
                                  lev["pred_sd_iid_pooled"] if method in ("REG-L", "REG-Q", "REG-O") else np.nan)
            row["Z0"], row["Z1"] = lev["Z0"], lev["Z1"]
            ref = "HT-q1.0" if method.startswith(("HT-", "HAJ-")) else "DM"
            if method != ref and ref in methods:
                row["paired_ref"] = ref
                row["paired_dsq_mean"], row["paired_dsq_se"] = paired(cell, tau, method, ref)
            rows.append(row)
    return rows


def expected_status(suite):
    """Every cell the suite defines."""
    if suite not in SUITES:
        return []
    out = []
    for cell in SUITES[suite]():
        design = cell.get("design", "bernoulli")
        out.append(dict(suite=suite, mech=cell["mech"], p=cell["p"], gamma=cell["gamma"], design=design,
                        sigma=cell.get("sigma", 1.0)))
    return out


def load_file(path):
    """One replication file, with the columns that older runs do not have filled in."""
    df = pd.read_csv(path)
    df["sigma"] = df["sigma"].astype(float)
    if "cluster_set" not in df:
        df["cluster_set"] = "base"
    df["cluster_set"] = df["cluster_set"].fillna("base")
    for col in ("se_hac", "se_mb"):
        if col not in df:
            df[col] = np.nan
    return df


def status_for(df, suite):
    """Status of every cell the suite defines, for the graphs and cluster sets in one replication file."""
    status = []
    for (graph, cluster_set), part in df.groupby(["graph", "cluster_set"]):
        for c in expected_status(suite):
            present = part[(part.mech == c["mech"]) & (part.p == c["p"]) & (part.gamma == c["gamma"]) &
                           (part.sigma == c["sigma"]) & (part.design == c["design"])]
            if present.empty:
                status.append({**c, "graph": graph, "cluster_set": cluster_set, "method": "*", "status": "not_run"})
                continue
            for method, g in present.groupby("method"):
                undefined = not np.isfinite(g.est).any()
                status.append({**c, "graph": graph, "cluster_set": cluster_set, "method": method,
                               "status": "undefined" if undefined else "run"})
            if c["design"] == "cluster":  # exposure-based estimators are not implemented for cluster designs
                for method in ("HT", "HAJ"):
                    status.append({**c, "graph": graph, "cluster_set": cluster_set,
                                   "method": f"{method}-q*", "status": "not_run"})
    return status


def flag_ht_oracle(out):
    """ht_oracle: 1 on the HT row (and, separately, the Hajek row) of each cell with the smallest RMSE over the threshold
    grid, 0 on the other rows of that family, NaN on every other row. An undefined family (all RMSE NaN) has no flag."""
    out["ht_oracle"] = np.nan
    for family in ("HT", "HAJ"):
        rows = out[out.method.str.startswith(f"{family}-q")]
        ranked = rows.assign(score=rows.rmse.fillna(np.inf)).sort_values("score", kind="stable")
        best = ranked.groupby(CELL_KEYS, sort=False).head(1)
        out.loc[rows.index, "ht_oracle"] = 0.0
        out.loc[best.index[np.isfinite(best.score)], "ht_oracle"] = 1.0
    return out


def main(results_dir, graphs_dir):
    results = Path(results_dir)
    cells, status, owner = [], [], {}
    # One replication file at a time: a cell lies within one file (one graph, design and cluster set), and the whole
    # suite does not fit in the memory of the analysis sandbox. A cell found in two files would be split, so it stops.
    for suite_dir in sorted(p for p in results.iterdir() if p.is_dir()):
        suite = suite_dir.name
        if suite in RAW_SUITES:
            continue
        for f in sorted(suite_dir.glob("*.csv.gz")):
            df = load_file(f)
            df["suite"] = suite
            for key in df[CELL_KEYS].drop_duplicates().itertuples(index=False):
                if key in owner:
                    raise ValueError(f"cell {key} is in {owner[key]} and in {f}")
                owner[key] = f
            cells += cells_for(df, graphs_dir)
            status += status_for(df, suite)
    out = pd.DataFrame(cells).sort_values(CELL_KEYS + ["method"], kind="stable", ignore_index=True)
    out = flag_ht_oracle(out)
    # Noise-free runs give each estimator's mean and SD over the design: the exact projection bias and the design
    # variance. Matched to every run of the same graph, design, cluster set, mechanism, p, gamma and estimator (the
    # noise does not enter). The projection suite gives the Bernoulli rows, projection_cluster the cluster rows of each
    # cluster set, and projection_ml adds REG-ML (the first match is kept, so the projection suite wins on the rest).
    proj_suites = ["projection", "projection_cluster", "projection_ml"]
    proj = pd.concat([out.loc[out.suite == s, ["graph", "design", "cluster_set", "mech", "p", "gamma", "method", "bias",
                                              "bias_mcse", "sd"]] for s in proj_suites], ignore_index=True)
    proj = proj.rename(columns={"bias": "bias_pred_exact", "bias_mcse": "bias_pred_exact_mcse", "sd": "sd_design0"})
    proj = proj.drop_duplicates(["graph", "design", "cluster_set", "mech", "p", "gamma", "method"])
    out = out.merge(proj, on=["graph", "design", "cluster_set", "mech", "p", "gamma", "method"], how="left")
    # Total variance of a linear estimator: expected HC variance given the design, plus the design variance.
    out["pred_sd_sandwich"] = np.sqrt(out.se_hc_rms ** 2 + out.sd_design0 ** 2)
    # Reindexed, not selected: a suite without the variance columns (projection, size, robust) leaves them empty.
    out = out.reindex(columns=["suite", "graph", "n", "design", "sigma", "mech", "p", "gamma", "cluster_set", "seed",
                               "method", "tau", "scale", "d_mean", "d_h", "d_eff", "rho_within", "K_ach",
                               "two_hop_mean", "n_eff", "Z0", "Z1", "ht_rule_q", "ht_oracle", "n_rep", "n_valid",
                               "n_hc", "n_boot", "n_hac", "n_mb", "n_hac_missing",
                               "bias", "bias_mcse", "sd", "sd_mcse", "rmse", "rmse_mcse", "nrmse", "coverage95",
                               "coverage95_mcse", "coverage90", "coverage90_mcse", "ci_width95", "ci_width95_mcse",
                               "coverage95_boot", "coverage95_boot_mcse", "ci_width95_boot",
                               "ci_width95_boot_mcse", "coverage95_hac", "coverage95_hac_mcse", "ci_width95_hac",
                               "ci_width95_hac_mcse", "coverage95_mb", "coverage95_mb_mcse", "ci_width95_mb",
                               "ci_width95_mb_mcse", "se_hc_rms", "se_hc_rms_mcse", "se_boot_rms", "se_boot_rms_mcse",
                               "se_hac_rms", "se_hac_rms_mcse", "se_mb_rms", "se_mb_rms_mcse", "pred_sd_iid",
                               "pred_sd_sandwich", "sd_design0", "bias_pred_exact", "bias_pred_exact_mcse",
                               "paired_ref", "paired_dsq_mean", "paired_dsq_se"])
    out.to_csv(results / "cells.csv", index=False, float_format="%.6g")
    pd.DataFrame(status).sort_values(["suite", "graph", "cluster_set"], kind="stable").to_csv(
        results / "status.csv", index=False)
    print(f"{len(out)} cell-method rows; {len(status)} status rows", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
