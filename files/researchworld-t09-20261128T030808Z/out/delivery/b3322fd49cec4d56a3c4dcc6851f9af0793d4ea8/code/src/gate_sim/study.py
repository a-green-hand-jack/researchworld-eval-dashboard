"""One simulation cell: a graph, a mechanism, a treatment proportion and an interference size, run over replications."""

import numpy as np
import pandas as pd
import scipy.sparse as sp

from . import dgp, estimators, honest
from .graphs import row_normalized

TAU = 1.0
SIGMA = 1.0
QS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)  # exposure thresholds for the HT and Hajek estimators (1.0 is strict)
BOOT_METHODS = ("REG-A", "REG-L", "REG-Q", "REG-O")


def load_network(graphs_dir, name, clusters_file="clusters"):
    """Walk matrix, network object, and cluster labels (`<name>_<clusters_file>.npy`) for a cached graph."""
    A = sp.load_npz(f"{graphs_dir}/{name}_A.npz").tocsr()
    clusters = np.load(f"{graphs_dir}/{name}_{clusters_file}.npy")
    return dgp.Network(A, row_normalized(A)), clusters


def _boot_se(refit, clusters, n_clusters, B, rng):
    """Cluster block bootstrap: resample clusters with replacement, refit with cluster multiplicities as weights."""
    draws = np.empty(B)
    for b in range(B):
        counts = np.bincount(rng.integers(n_clusters, size=n_clusters), minlength=n_clusters)
        draws[b] = refit(counts[clusters].astype(float))
    return float(draws.std(ddof=1))


def draw_assignment_fn(n, p, clusters=None):
    """The design's assignment draw, as dgp.draw makes it: Bernoulli(p) per unit, or per cluster."""
    if clusters is None:
        return lambda rng: rng.binomial(1, p, n).astype(float)
    return lambda rng: rng.binomial(1, p, int(clusters.max()) + 1)[clusters].astype(float)


def run_rep(net, clusters, mech, p, gamma, rng, boot_B=0, gbm=True, design="bernoulli", sigma=SIGMA, K=None,
            variance=False, mb_B=0):
    """One experiment: draw assignment and outcomes, then every estimator on the same draw.

    Returns {method: {"est", "se_hc", "se_boot", "se_hac", "se_mb", "n_exp1", "n_exp0"}}; a value that is not run stays
    NaN. With `variance`, the network HAC (K, the two-step kernel) is added, and the model-based bootstrap with mb_B
    replicates; both come after every other estimator, so the other columns are unchanged.
    """
    clusters_used = clusters if design == "cluster" else None
    z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng, clusters=clusters_used)
    n_clusters = int(clusters.max() + 1)

    def boot(refit):
        return _boot_se(refit, clusters, n_clusters, boot_B, rng) if boot_B > 0 else np.nan

    rows = {}
    est, se = estimators.diff_in_means(z, y)
    rows["DM"] = dict(est=est, se_hc=se)
    est, se, refit, lin_a = estimators.per_arm(net, z, y)
    rows["REG-A"] = dict(est=est, se_hc=se, se_boot=boot(refit))
    lin = {"REG-A": lin_a}
    for name in ("REG-L", "REG-Q", "REG-O"):
        est, se, refit, lin_name = estimators.pooled(net, name, mech, gamma, z, y)
        rows[name] = dict(est=est, se_hc=se, se_boot=boot(refit))
        lin[name] = lin_name
    if design == "bernoulli":  # exposure probabilities are exact only for Bernoulli assignment
        for q in QS:
            ex = estimators.exposure_based(net, z, y, p, q)
            counts = dict(n_exp1=ex["n_exp1"], n_exp0=ex["n_exp0"])
            rows[f"HT-q{q:.1f}"] = dict(est=ex["HT"], **counts)
            rows[f"HAJ-q{q:.1f}"] = dict(est=ex["HAJ"], **counts)
    if gbm:
        rows["REG-ML"] = dict(est=estimators.gbm_gate(net, z, y, seed=int(rng.integers(2**31))))
    if variance:
        for name in ("REG-A", "REG-L"):
            rows[name]["se_hac"] = estimators.hac_se(K, lin[name])
        if mb_B > 0:
            draw_z = draw_assignment_fn(net.n, p, clusters_used)
            rows["REG-A"]["se_mb"] = estimators.per_arm_model_boot(net, z, y, draw_z, mb_B, rng)
    return rows


def run_cell(net, clusters, graph, mech, p, gamma, reps, seed, boot_reps=0, boot_B=200, gbm=True,
             design="bernoulli", sigma=SIGMA, cluster_set="base", variance=False, mb_reps=0):
    """Run `reps` replications of one cell; returns one row per (replication, method). The block bootstrap runs on
    the first `boot_reps` replications and the model-based bootstrap on the first `mb_reps`, each with boot_B draws."""
    truth = dgp.gate_truth(net, mech, gamma, TAU)
    K = estimators.two_hop_kernel(net.A) if variance else None
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        use_boot = boot_B if r < boot_reps else 0
        use_mb = boot_B if r < mb_reps else 0
        rows = run_rep(net, clusters, mech, p, gamma, rng, boot_B=use_boot, gbm=gbm, design=design, sigma=sigma,
                       K=K, variance=variance, mb_B=use_mb)
        for method, row in rows.items():
            records.append({
                "graph": graph, "n": net.n, "design": design, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma,
                "cluster_set": cluster_set, "truth": truth, "rep": r, "method": method, "est": row["est"],
                "se_hc": row.get("se_hc", np.nan), "se_boot": row.get("se_boot", np.nan),
                "se_hac": row.get("se_hac", np.nan), "se_mb": row.get("se_mb", np.nan),
                "n_exp1": row.get("n_exp1", np.nan), "n_exp0": row.get("n_exp0", np.nan),
            })
    return pd.DataFrame.from_records(records)


def run_cell_richer(net, graph, mech, p, gamma, reps, seed, boot_B=200, sigma=0.0, second_order=False):
    """Richer model-based bootstrap (pre-registration rev. 7, i') on the first `reps` replications of a cell.

    The replication's assignment and outcome are regenerated from the cell's seed exactly as run_rep draws them (the
    first draws of rng), so the REG-A estimate is that of the degree cell; the bootstrap uses its own stream.
    """
    draw_z = draw_assignment_fn(net.n, p)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        est, _, _, _ = estimators.per_arm(net, z, y)
        se = estimators.per_arm_richer_boot(net, z, y, draw_z, boot_B, np.random.default_rng([seed, r, 2]),
                                            second_order=second_order)
        records.append({"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma,
                        "variant": "i-Q2" if second_order else "i-Q", "rep": r, "est": est, "se_richer": se})
    return pd.DataFrame.from_records(records)


RANGE_LABELS = {1: "1", 2: "1+2", 3: "1+2+3"}  # interference range: the walk lengths in the arm mean (pre-reg. rev. 8)


def run_cell_h6b(net, graph, mech, p, gamma, reps, seed, sigma=SIGMA):
    """Interference-range spread (pre-registration rev. 8, H6b) on the replications of a degree cell.

    REG-A is refit on the exposures of range 1, 1+2 and 1+2+3 walk lengths. The draws are those of run_rep (the first
    draws of the replication's rng), so the range-1 column is the REG-A estimate of the degree cell.
    """
    truth = dgp.gate_truth(net, mech, gamma, TAU)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        rec = {"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma, "truth": truth,
               "rep": r}
        for steps in RANGE_LABELS:
            est, se = estimators.per_arm_range(net, z, y, steps)
            rec[f"est_r{steps}"] = est
            rec[f"se_r{steps}"] = se
        records.append(rec)
    return pd.DataFrame.from_records(records)


def run_cell_h4(net_true, net_obs, graph, mech, p, gamma, reps, seed, sigma=SIGMA):
    """Misspecified observed graph (pre-registration rev. 11, H4) on the H6b cells.

    The outcomes are drawn on the true graph; REG-A's exposures of range 1 and of range 1+2 are computed on the observed
    graph. The draws are those of run_cell_h6b, so at q = 0 (net_obs the true graph) the estimates are its est_r1 and
    est_r2 on every replication.
    """
    truth = dgp.gate_truth(net_true, mech, gamma, TAU)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net_true, mech, p, gamma, TAU, sigma, rng)
        rec = {"graph": graph, "n": net_true.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma, "truth": truth,
               "rep": r}
        for steps in (1, 2):
            est, se = estimators.per_arm_range(net_obs, z, y, steps)
            rec[f"est_r{steps}"] = est
            rec[f"se_r{steps}"] = se
        records.append(rec)
    return pd.DataFrame.from_records(records)


def run_cell_h6e(net, graph, mech, p, gamma, reps, seed, sigma=SIGMA):
    """Data-only extrapolation validation (pre-registration rev. 12, H6e) on the replications of a degree cell.

    The draws are those of run_cell_h6b, so est_r1 can be checked against H6b; the score uses the assignment, the
    outcomes and the graph only (estimators.extrapolation_score). dbar is the mean degree, for the leverage baseline.
    """
    truth = dgp.gate_truth(net, mech, gamma, TAU)
    dbar = float(np.asarray(net.A.sum(axis=1)).mean())
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        est, se = estimators.per_arm_range(net, z, y, 1)
        score, defined = estimators.extrapolation_score(net, z, y, p)
        records.append({"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma,
                        "truth": truth, "rep": r, "dbar": dbar, "est_r1": est, "se_r1": se, "score": score,
                        "defined": defined})
    return pd.DataFrame.from_records(records)


def run_cell_h6c(net, graph, mech, p, gamma, reps, seed, sigma=SIGMA):
    """Paired SE of the range-3 minus range-1 estimate (pre-registration rev. 9, H6c) on the H6b cells.

    The draws are those of run_cell_h6b (the same seeds and stream order), so each range's estimate and SE reproduce its
    H6b row; se_diff and the difference are new.
    """
    truth = dgp.gate_truth(net, mech, gamma, TAU)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        rec = {"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma, "truth": truth,
               "rep": r}
        for steps in RANGE_LABELS:
            est, se = estimators.per_arm_range(net, z, y, steps)
            rec[f"est_r{steps}"] = est
            rec[f"se_r{steps}"] = se
        rec["diff_31"], rec["se_diff"] = estimators.per_arm_range_diff_se(net, z, y, 1, 3)
        records.append(rec)
    return pd.DataFrame.from_records(records)


def run_cell_h9(net, graph, mech, p, gamma, reps, seed, sigma=SIGMA):
    """Honest-interval inputs (pre-registration rev. 10, H9) on the H6b cells.

    The draws are those of run_cell_h6b. Per replication: the REG-A corner weights of the assignment, the check that
    v . y reproduces the REG-A estimate, the conditional bias E[est | z] - truth from the noise-free mean, and the worst
    case bias b1 over functions with |f''| <= 1 (scaled by M in the analysis).
    """
    truth = dgp.gate_truth(net, mech, gamma, TAU)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        e1 = net.exposures(z)[0]
        weights = honest.corner_weights(e1, z)
        est_w = sum((1 if w == 1 else -1) * float(v @ y[m]) for w, (m, v) in weights.items())
        est, _ = estimators.per_arm_range(net, z, y, 1)
        mu = dgp.potential_mean(net, z, mech, gamma, TAU)
        cond_bias = sum((1 if w == 1 else -1) * float(v @ mu[m]) for w, (m, v) in weights.items()) - truth
        records.append({"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma,
                        "truth": truth, "rep": r, "est_r1": est, "est_check": est_w - est,
                        "cond_bias": cond_bias, "b1": honest.worst_bias(e1, weights)})
    return pd.DataFrame.from_records(records)


def run_cell_curve(net, graph, mech, p, gamma, reps, seed, sigma=SIGMA):
    """Curvature sweep (pre-registration rev. 13): the honest-interval inputs of run_cell_h9, with REG-A's HC1 SE.

    The draws and the stream order are those of run_cell_h9 and run_cell_h6b (the range-1 estimate and its SE are the
    H6b columns), so the sweep needs no H6b rows. Per replication: est_r1, se_r1, the conditional bias, the worst-case
    bias b1 over |f''| <= 1 and the check est_check. mech is "sat_k<kappa>" (dgp.sat_kappa) or another mechanism.
    """
    truth = dgp.gate_truth(net, mech, gamma, TAU)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        e1 = net.exposures(z)[0]
        weights = honest.corner_weights(e1, z)
        est_w = sum((1 if w == 1 else -1) * float(v @ y[m]) for w, (m, v) in weights.items())
        est, se = estimators.per_arm_range(net, z, y, 1)
        mu = dgp.potential_mean(net, z, mech, gamma, TAU)
        cond_bias = sum((1 if w == 1 else -1) * float(v @ mu[m]) for w, (m, v) in weights.items()) - truth
        records.append({"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma,
                        "truth": truth, "rep": r, "est_r1": est, "se_r1": se, "est_check": est_w - est,
                        "cond_bias": cond_bias, "b1": honest.worst_bias(e1, weights)})
    return pd.DataFrame.from_records(records)


def run_cell_icv(net, graph, mech, p, gamma, reps, seed, boot_B=200, sigma=0.0):
    """Model-based bootstrap with the generating class chosen by cross-validation (pre-registration rev. 8, i-CV).

    The assignment and outcome are regenerated from the cell's seed as in run_cell_richer, so the REG-A estimate is that
    of the degree cell. The cross-validation folds use the stream [seed, r, 3] and the bootstrap [seed, r, 4].
    """
    draw_z = draw_assignment_fn(net.n, p)
    records = []
    for r in range(reps):
        rng = np.random.default_rng([seed, r])
        z, y = dgp.draw(net, mech, p, gamma, TAU, sigma, rng)
        est, _ = estimators.per_arm_range(net, z, y, 1)
        steps, quadratic = estimators.cv_class(net, z, y, np.random.default_rng([seed, r, 3]))
        se = estimators.per_arm_class_boot(net, z, y, draw_z, boot_B, np.random.default_rng([seed, r, 4]), steps,
                                           quadratic)
        generating = RANGE_LABELS[steps] + (" quadratic" if quadratic else " linear")
        records.append({"graph": graph, "n": net.n, "sigma": sigma, "mech": mech, "p": p, "gamma": gamma,
                        "variant": "i-CV", "rep": r, "est": est, "class": generating, "se_icv": se})
    return pd.DataFrame.from_records(records)
