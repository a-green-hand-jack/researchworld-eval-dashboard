"""Run fixed-graph, paired one-allocation Monte Carlo experiments."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import binom

from .design import DESIGNS, Design
from .graphs import cut_fraction, graph, partition, rng, suite
from .models import (CANDIDATES, FIXED, PENALTY, curvature_knots, curvature_sensitivity,
                     cv_prediction_losses, model_matrices, noise_sd, weights)


MECHANISMS = ("linear", "cubic", "tail", "threshold", "two_hop", "heterogeneous")
RHOS = (0., 0.5)
TAU = 0.5
CURVATURE = {"linear": 0., "cubic": 9., "tail": 48.}
REGRESSIONS = (*FIXED, "oracle")
METHODS = ("dm", *REGRESSIONS, "cv", "hajek_exact", "hajek_fraction", "ht_exact", "ht_fraction",
           "score1", "score3")


def mechanism(z, s, s2, b):
    return np.column_stack([
        s,
        s + 0.375 * (2*s - 1)**3,
        s + 0.5 * (np.maximum(4*s - 3, 0.)**3 - np.maximum(1 - 4*s, 0.)**3),
        s + (s >= 0.8),
        0.2*s + 0.8*s2,
        s + 0.6*np.tanh(b)*s + 0.5*z*s,
    ])


def obs_noise(raw, block, groups):
    return np.column_stack([np.sqrt(1-rho)*raw + np.sqrt(rho)*block[groups] for rho in RHOS])


def exact_float(v):
    return float(v) if np.isfinite(v) else None


def graph_setup(spec, datadir):
    A, seed = graph(spec, datadir)
    n = A.shape[0]
    labels = {f"aligned{k}": partition(A, k, int(rng(3, spec.id, k).integers(2**31)))
              for k in (20, 80)}
    for k in (20, 80):
        labels[f"shuffled{k}"] = rng(4, spec.id, k).permutation(labels[f"aligned{k}"])
    groups = labels["aligned20"]
    folds = (rng(5, spec.id).permutation(20) % 3)[groups]
    D = np.diff(A.indptr)
    b = np.log1p(D)
    b = (b - b.mean()) / b.std() if b.std() > 1e-12 else np.zeros(n)
    P = sparse.diags(1. / D) @ A
    designs = {d: Design(d, A, labels.get(d)) for d in DESIGNS}
    # Under individual p=.5 assignment, union bound on ever leaving [1/4,3/4].
    tail_prob = 2 * binom.cdf((D - 1) // 4, D, 0.5)
    blind_lb = max(0., 1. - tail_prob.sum())
    meta = {"graph_id": spec.id, "graph_name": spec.name, "family": spec.family,
            "graph_rep": spec.graph_rep, "networkx_seed": seed,
            "n": n, "n_nominal": spec.n_nominal, "d_nominal": spec.d_nominal,
            "edges": int(A.nnz // 2), "isolates_dropped": spec.n_nominal - n,
            "degree_min": int(D.min()), "degree_mean": D.mean(), "degree_max": int(D.max()),
            "degree_sd": D.std(), "iid_blind_probability_union_lb": blind_lb}
    truth = TAU + (mechanism(np.ones(n), np.ones(n), np.ones(n), b) -
                   mechanism(np.zeros(n), np.zeros(n), np.zeros(n), b)).mean(axis=0)
    design_meta = []
    for d, design in designs.items():
        sizes = np.ones(n, dtype=int) if design.labels is None else np.bincount(design.labels)
        design_meta.append({**meta, "design": d, "assignment_units": int(design.k),
                            "cluster_min_size": int(sizes.min()), "cluster_max_size": int(sizes.max()),
                            "edge_cut_fraction": 1. if design.labels is None else cut_fraction(A, design.labels),
                            "closed_group_mean": design.m.mean(), "closed_group_max": int(design.m.max()),
                            **design.diagnostics()})
    return P, b, groups, folds, truth, designs, design_meta


def simulate_trial(spec, rep, design, P, b, groups, folds, truth):
    n = len(b)
    g = rng(2, spec.id, rep)
    bits = g.integers(0, 2, size=n).astype(float)[:design.k]
    raw, block = g.standard_normal(n), g.standard_normal(20)
    z, k_on, s = design.exposure(bits)
    s2 = np.clip(P @ s, 0., 1.)
    spill = mechanism(z, s, s2, b)
    signal = 0.75 + 0.25*b[:, None] + TAU*z[:, None] + spill
    noise = obs_noise(raw, block, groups)
    y = (signal[:, :, None] + noise[:, None, :]).reshape(n, -1)
    estimate = {name: np.full(y.shape[1], np.nan) for name in METHODS}
    bias = {name: np.full(signal.shape[1], np.nan) for name in ("dm", *REGRESSIONS)}
    masks = design.endpoint_masks(z, k_on)
    trial = {"graph_id": spec.id, "design": design.name, "rep": rep,
             "treated_n": int(z.sum()), "s_min": s.min(), "s_max": s.max(), "s_sd": s.std(),
             "s_low_n": int((s <= 0.25).sum()), "s_high_n": int((s >= 0.75).sum()),
             "blind": bool(s.min() >= 0.25 and s.max() <= 0.75),
             "exact_on_n": int(masks[0].sum()), "exact_off_n": int(masks[1].sum()),
             "fraction_on_n": int(masks[2].sum()), "fraction_off_n": int(masks[3].sum())}
    ws = {"dm": (z/z.sum() - (1-z)/(n-z.sum())) if 0 < z.sum() < n else None}
    mats = model_matrices(z, s, s2, b)
    grams = {name: vals[0].T @ vals[0] for name, vals in mats.items() if name != "spline_strong"}
    grams["spline_strong"] = grams["spline_weak"]
    for name in FIXED:
        ws[name] = weights(*mats[name], PENALTY[name], grams[name])
    knots = curvature_knots(s)
    for name, w in ws.items():
        trial[f"kappa_{name}"] = np.nan
        trial[f"iid_sd_{name}"] = np.nan
        trial[f"spatial_sd_{name}"] = np.nan
        if w is None:
            continue
        if name != "dm":
            trial[f"kappa_{name}"] = curvature_sensitivity(knots, w)
        trial[f"iid_sd_{name}"] = noise_sd(w, groups, RHOS[0])
        trial[f"spatial_sd_{name}"] = noise_sd(w, groups, RHOS[1])
        estimate[name] = w @ y
        bias[name] = w @ signal - truth
    # The oracle sees the correct spillover feature and its graph-average endpoint
    # contrast, not its coefficient, residuals, or true treatment effect.
    base = mats["linear"][0][:, [0, 1, *range(3, mats["linear"][2])]]
    oracle_sds = np.full((len(MECHANISMS), len(RHOS)), np.nan)
    for j in range(len(MECHANISMS)):
        X = np.column_stack([base, spill[:, j]])
        c = np.r_[0., 1., np.zeros(base.shape[1]-2), truth[j]-TAU]
        w = weights(X, c, len(c))
        if w is not None:
            sl = slice(j*len(RHOS), (j+1)*len(RHOS))
            estimate["oracle"][sl] = w @ y[:, sl]
            bias["oracle"][j] = w @ signal[:, j] - truth[j]
            oracle_sds[j] = [noise_sd(w, groups, rho) for rho in RHOS]
    xy = {name: mats[name][0].T @ y for name in CANDIDATES if name != "spline_strong"}
    xy["spline_strong"] = xy["spline_weak"]
    losses = cv_prediction_losses(mats, y, folds, grams, xy)
    endpoint_ok = np.array([ws[name] is not None for name in CANDIDATES])
    chosen = np.argmin(np.where(endpoint_ok[:, None], losses, np.inf), axis=0)
    estimate["cv"] = np.choose(chosen, [estimate[name] for name in CANDIDATES])
    estimate.update(design.endpoint_estimates(y, masks))
    ww1, ww3 = design.moment_weights(bits, z, k_on)
    estimate["score1"], estimate["score3"] = ww1 @ y, ww3 @ y
    rows = []
    for j, name in enumerate(MECHANISMS):
        for l, rho in enumerate(RHOS):
            k = j*len(RHOS) + l
            rows.append({"graph_id": spec.id, "design": design.name, "rep": rep,
                         "mechanism": name, "rho": rho, "truth": truth[j],
                         "cv_chosen": CANDIDATES[chosen[k]] if endpoint_ok.any() else None,
                         **{f"cv_mse_{c}": losses[h, k] for h, c in enumerate(CANDIDATES)},
                         **{f"estimate_{m}": float(a[k]) for m, a in estimate.items()},
                         **{f"conditional_bias_{m}": float(a[j]) for m, a in bias.items()},
                         "oracle_conditional_noise_sd": oracle_sds[j, l]})
    return trial, rows


def run_graph(spec, reps, datadir, output):
    start = time.monotonic()
    P, b, groups, folds, truth, designs, meta = graph_setup(spec, datadir)
    for d, design in designs.items():
        trials, results = [], []
        for rep in range(reps):
            row, result = simulate_trial(spec, rep, design, P, b, groups, folds, truth)
            trials.append(row)
            results.extend(result)
        pd.DataFrame(trials).to_parquet(output / f"trial_{spec.id:02d}_{d}.parquet", index=False)
        pd.DataFrame(results).to_parquet(output / f"outcome_{spec.id:02d}_{d}.parquet", index=False)
    (output / f"graph_{spec.id:02d}.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{spec.id}: {spec.name}, {reps} replicates/design, {time.monotonic()-start:.2f}s", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", default="data")
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--reps", default=400, type=int)
    p.add_argument("--ids", default=None, help="Comma-separated graph IDs; default entire suite")
    args = p.parse_args()
    if args.reps <= 0:
        p.error("--reps must be positive")
    args.output.mkdir(parents=True, exist_ok=True)
    ids = [int(i) for i in args.ids.split(",")] if args.ids else range(len(suite()))
    for i in ids:
        run_graph(suite()[i], args.reps, args.data_dir, args.output)


if __name__ == "__main__":
    main()
