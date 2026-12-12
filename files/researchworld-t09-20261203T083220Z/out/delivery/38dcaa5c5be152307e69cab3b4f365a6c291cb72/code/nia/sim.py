"""Run one simulation cell: one world (graph + outcome model), one design, many assignments."""
import numpy as np

from . import designs as D
from . import estimators as E
from .mechanisms import World

ALL_EST = ["dm", "ht_q1", "haj_q1", "ht_q75", "haj_q75", "ols_rho", "ols_cnt", "ols_2hop", "ols_quad",
           "ols_rich", "lasso", "gbm"]
Z95 = 1.959964


def run_cell(A, mech, design="bernoulli", p=0.5, R=300, est=("dm", "ols_rho"), seed=0, world_kw=None,
             labels=None, chunk=100, cr_labels=None, M=3000, graph_noise=None):
    """Returns (rows, info): rows = list of per-estimator dicts, info = gate and world facts.

    design: 'bernoulli' or 'cluster' (needs `labels`); the estimators' exposure features use the graph
    `A`; if `graph_noise` is a function A -> A_obs the *regression/exposure features* are computed on the
    perturbed graph while outcomes are generated on the true one.
    cr_labels: cluster ids for cluster-robust SEs (defaults to `labels`).
    """
    world_kw = dict(world_kw or {})
    w = World(A, mech, seed=seed, **world_kw)
    wf = w if graph_noise is None else World(graph_noise(A), mech, seed=seed, **world_kw)  # feature world
    gate = w.gate()
    rng = np.random.default_rng([seed, 7919])
    sampler = (lambda b: D.bernoulli(w.n, p, b, rng)) if design == "bernoulli" else (lambda b: D.cluster(labels, p, b, rng))
    cr = cr_labels if cr_labels is not None else labels
    ols_names = [e for e in est if e in E.LINEAR_SETS]
    c1, c0 = E.corner_bank(wf, 1.0), E.corner_bank(wf, 0.0)
    expo = {}
    for q, key in ((1.0, "q1"), (0.75, "q75")):
        if any(e.endswith(key) for e in est):
            expo[q] = E.exposure_probs(wf, p, q, design, sampler=sampler, M=M)
    acc = {e: dict(est=[], se=[], se_cr=[], fail=[]) for e in est}
    done = 0
    while done < R:
        b = min(chunk, R - done)
        Z = sampler(b)
        Y = w.outcome(Z, rng)
        F = E.feature_bank(wf, Z)
        for e in est:
            a = acc[e]
            if e == "dm":
                a["est"].append(E.diff_means(Z, Y))
            elif e.startswith(("ht_", "haj_")):
                q = 1.0 if e.endswith("q1") else 0.75
                ht, haj, fail = E.exposure_estimators(wf, Z, Y, q, *expo[q])
                a["est"].append(ht if e.startswith("ht") else haj)
                a["fail"].append(fail)
            elif e in E.LINEAR_SETS:
                est_, se_, secr_ = E.ols_gate(F, Y, E.LINEAR_SETS[e], c1, c0, cr)
                a["est"].append(est_); a["se"].append(se_); a["se_cr"].append(secr_)
            elif e == "lasso":
                a["est"].append(E.learner_gate(F, Y, E.LASSO_LIB, c1, c0, "lasso", seed))
            elif e == "gbm":
                a["est"].append(E.learner_gate(F, Y, E.GBM_FEATS, c1, c0, "gbm", seed))
        done += b
    rows = []
    for e in est:
        a = acc[e]
        x = np.concatenate(a["est"])
        err = x - gate
        row = dict(estimator=e, gate=gate, n_rep=len(x), bias=err.mean(), mse=(err ** 2).mean(),
                   rmse=np.sqrt((err ** 2).mean()), sd=x.std(ddof=1), mean_est=x.mean())
        if a["se"]:
            se = np.concatenate(a["se"])
            row.update(se_mean=se.mean(), cover=float((np.abs(err) <= Z95 * se).mean()))
            if cr is not None:
                secr = np.concatenate(a["se_cr"])
                row.update(se_cr_mean=secr.mean(), cover_cr=float((np.abs(err) <= Z95 * secr).mean()))
        if a["fail"]:
            row["fail_rate"] = float(np.concatenate(a["fail"]).mean())
        rows.append(row)
    info = dict(gate=gate, n=w.n)
    return rows, info
