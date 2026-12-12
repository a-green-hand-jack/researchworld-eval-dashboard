"""Shared experiment plumbing: cell seeding, running a cell, and writing per-cell rows + raw estimates."""
import hashlib
import os
import time

import numpy as np
import pandas as pd

from gatelib import graphs, mechanisms as mech, simulate as sim, theory as th

RES = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RES, exist_ok=True)

THEORY_MAPS = {"frac", "count", "both", "frac_int", "frac_quad", "count_dm", "frac_deg", "count_deg"}  # one-hop


def seed_of(*key):
    return int(hashlib.sha256("|".join(map(str, key)).encode()).hexdigest()[:8], 16)


def run_cell(gname, A, gseed, mname, mkw, p, sigma, R, fmaps, tag, extra=("dm",), theory=True, graph_label=None,
             design="bernoulli", clusters=None, p_units=None, meta=None):
    """One (graph, mechanism, p, sigma) cell; one row per estimator. Returns (rows, raw)."""
    m = mech.get(mname, **mkw)
    cell = sim.Cell(A, m, sigma=sigma, seed=seed_of(tag, gname, gseed, "a"))
    e = cell.expo
    sseed = seed_of(tag, gname, gseed, mname, str(mkw), p, sigma, design)
    t0 = time.time()
    est = sim.run(cell, p, R, sseed, fmaps=fmaps, extra=extra, design=design, clusters=clusters, p_units=p_units)
    el = time.time() - t0
    rows, raw = [], {}
    base = dict(block=tag, graph=graph_label or gname, graph_seed=gseed, n=e.n, dbar=e.dbar, d_harm=1 / np.mean(1 / e.d),
                d_max=e.d.max(), mech=mname, beta_deg=mkw.get("beta_deg", 0.0), sd_u=mkw.get("sd_u", 0.0), p=p, sigma=sigma,
                design=design, seed=sseed, gate=cell.gate, secs=el,
                kappa_s=th.kappa_s(m, p), cov010=th.endpoint_coverage(e.d, p, 0.10), cov025=th.endpoint_coverage(e.d, p, 0.25))
    if meta:
        base.update(meta)
    for k, v in est.items():
        row = dict(base, est=k)
        row.update(sim.summarize(v, cell.gate))
        if theory and k in THEORY_MAPS and m.one_hop and design == "bernoulli":
            T = th.population(e.d, p, m, cell.a, k, sigma=sigma)
            row.update(th_bias=T["bias"], th_var_iid=T["var_iid"], th_var_sw=T["var_sandwich"], leverage=T["leverage"])
        if k == "frac" and sigma > 0 and base["sd_u"] == 0 and base["beta_deg"] == 0:
            row.update(closed_var=th.var_fraction_closed(e.d, p, sigma))
        if k == "count" and sigma > 0 and base["sd_u"] == 0 and base["beta_deg"] == 0:
            row.update(closed_var=th.var_count_closed(e.d, p, sigma))
        rows.append(row)
        raw[f"{tag}|{base['graph']}|{gseed}|{mname}|bd{base['beta_deg']}|u{base['sd_u']}|p{p}|s{sigma}|{k}|{e.n}|{e.dbar:.2f}"] = v.astype(np.float32)
    return rows, raw


def save(rows, raw, name):
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, f"{name}.csv"), index=False)
    np.savez_compressed(os.path.join(RES, f"{name}_raw.npz"), **raw)
    return df
