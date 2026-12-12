"""Experiment engine: one task = one realised graph (+ frozen potential outcomes) x R assignments.

A *cell* is a dict spec; `run_graph_rep(spec, g)` returns one row per assignment with every estimate,
the exact tau, the exact-projection (population-fit) estimate of each regression estimator, and the
graph / design coordinates (degree statistics, exposure-sd summaries).
"""
from __future__ import annotations

import hashlib
import json
import time

import numpy as np

from . import designs as D
from . import estimators as E
from .graphs import make_graph
from .outcomes import Mech, Outcome

REG_NAMES = ["L", "Lc", "Lcd", "LD", "Q", "C", "G", "O", "Lp", "Qp", "Cp", "Lg2", "Lc2", "Lgc"]


def spec_seed(spec: dict, g: int) -> list[int]:
    h = hashlib.sha256(json.dumps({k: v for k, v in spec.items() if k not in ("G", "R", "tag")},
                                  sort_keys=True).encode()).digest()
    return [int.from_bytes(h[:8], "little") % (2**63), g, int(spec.get("seed", 0))]


def make_sampler(G, design, rng_cluster):
    """returns (sampler(rng)->z, cluster or None)"""
    p = design["p"]
    if design["type"] == "bern":
        return (lambda rng: D.bernoulli(G, p, rng)), None
    if design["type"] == "gcr":
        if "radius" in design:
            lab = D.ball_partition(G, design["radius"], rng_cluster)
        elif "louvain_res" in design:
            lab = D.louvain_partition(G, design["louvain_res"], rng_cluster)
        elif design.get("planted") and G.blocks is not None:
            lab = G.blocks
        else:
            raise ValueError(design)
        C = D.Cluster(G, lab)
        return (lambda rng: C.assign(p, rng)), C
    if design["type"] == "mix":
        u = design["unit"]
        if u == "unit":
            lab = np.arange(G.n)
        elif u.startswith("ball"):
            lab = D.ball_partition(G, int(u[4:]), rng_cluster)
        elif u == "planted":
            lab = G.blocks
        elif u.startswith("louvain"):
            lab = D.louvain_partition(G, float(u[7:] or 1.0), rng_cluster)
        else:
            raise ValueError(design)
        S = D.MixSampler(G, lab, design["levels"])
        return S, S.C
    raise ValueError(design)


def projection(name, G, O, sampler, R, rng, Gf=None):
    """Population (design-averaged) OLS fit: coefficients solving E[x x'] b = E[x y]; returns
    (tau_proj, L_pop = dphi' M^-1 dphi) with M = E[x x'].  Monte-Carlo over R assignments, no noise."""
    n = G.n
    Gf = Gf or G
    M = 0
    v = 0
    pown = np.full(n, 0.5) if isinstance(sampler, D.MixSampler) else None
    X1 = E.feat(name, Gf, np.ones(n), O.m, pown)
    X0 = E.feat(name, Gf, np.zeros(n), O.m, pown)
    dphi = (X1 - X0).mean(0)
    for _ in range(R):
        z = sampler(rng)
        X = E.feat(name, Gf, z, O.m, getattr(sampler, "last_p", None))
        M = M + X.T @ X / n
        v = v + X.T @ O.y(z) / n
    M, v = M / R, v / R
    if not (np.isfinite(M).all() and np.isfinite(v).all()):
        return np.nan, np.nan
    try:
        P = np.linalg.pinv(M, hermitian=True, rcond=1e-11)
    except np.linalg.LinAlgError:
        P = np.linalg.pinv(M, rcond=1e-11)
    return float(dphi @ P @ v), float(dphi @ P @ dphi)


def perturb_graph(G, gobs: dict, rng):
    """Observed graph = true graph with a share `miss` of edges deleted and `false` x m random edges added."""
    from .graphs import Graph, _from_pairs
    import scipy.sparse as sp
    U = sp.triu(G.A, 1).tocoo()
    m = len(U.row)
    keep = rng.random(m) >= gobs.get("miss", 0.0)
    nf = int(round(gobs.get("false", 0.0) * m))
    i = np.r_[U.row[keep], rng.integers(0, G.n, nf)]
    j = np.r_[U.col[keep], rng.integers(0, G.n, nf)]
    A = _from_pairs(G.n, i, j)
    # isolated nodes in the observed graph keep degree 1 via a self-consistent fallback: add one random edge
    dd = np.asarray(A.sum(1)).ravel()
    iso = np.where(dd == 0)[0]
    while len(iso):
        A = A + _from_pairs(G.n, iso, (iso + rng.integers(1, G.n, len(iso))) % G.n)   # partner != itself
        A.data[:] = 1.0
        iso = np.where(np.asarray(A.sum(1)).ravel() == 0)[0]
    return Graph(A.tocsr(), G.name + "~obs")


def stag(G, O, T, deg, rng, fresh=0.0):
    """Staggered rollout with T+1 measurements (stages p_t = t/T, nested random order); polynomial of degree
    `deg` fitted to stage means, extrapolated to p=1 and p=0.  `fresh`>0: fresh noise sd per measurement
    replaces the frozen noise (no persistent unit effect)."""
    u = rng.random(G.n)
    ps = np.arange(T + 1) / T
    means = []
    for p_t in ps:
        z = (u <= p_t).astype(float) if p_t > 0 else np.zeros(G.n)
        y = O.y(z)
        if fresh > 0:
            y = y - O.noise + fresh * rng.standard_normal(G.n)
        means.append(y.mean())
    c = np.polyfit(ps, means, deg)
    return float(np.polyval(c, 1.0) - np.polyval(c, 0.0))


def run_graph_rep(spec: dict, g: int) -> list[dict]:
    ss = np.random.SeedSequence(spec_seed(spec, g))
    r_graph, r_noise, r_clu, r_assign, r_proj, r_ml = [np.random.default_rng(s) for s in ss.spawn(6)]
    G = make_graph(spec["graph"], r_graph)
    m = Mech(**spec.get("mech", {}))
    O = Outcome(G, m, r_noise)
    design = spec["design"]
    sampler, C = make_sampler(G, design, r_clu)
    Gf = G                                   # graph the analyst uses for features
    if spec.get("gobs"):
        Gf = perturb_graph(G, spec["gobs"], np.random.default_rng(ss.spawn(1)[0]))
    p = design["p"]
    ests = spec.get("ests", ["DM", "L", "O"])
    se_for = spec.get("se_for", ["L"])
    need_K = bool(se_for) and spec.get("hac", True)
    mixed = design["type"] == "mix"
    K = (D.dependence_kernel(G, C) if (mixed or (C is not None and spec.get("cluster_kernel"))) else Gf.K2) if need_K else None
    kx = {}                                  # extra dependence kernels for the variance (columns se_<name>, coef_se_<name>)
    for nm in spec.get("kernels", []):
        if nm == "blk" and C is not None:    # units of the same cluster are dependent, clusters independent
            kx["blk"] = (C.P @ C.P.T).tocsr()
        elif nm == "k2":
            kx["k2"] = Gf.K2
        elif nm == "k4":
            kx["k4"] = Gf.K4
    st = G.stats()
    d = G.deg
    s_i = sampler.exposure_sd() if mixed else (C.exposure_sd(p) if C is not None else D.bernoulli_exposure_sd(G, p))
    base = dict(g=g, n=G.n, dbar=st["dbar"], dharm=st["dharm"], dcv=st["dcv"], dmax=st["dmax"],
                s_rms=float(np.sqrt(np.mean(s_i ** 2))), s_mean=float(np.mean(s_i)), s_max=float(s_i.max()),
                p=p, tau=O.tau, scale=O.scale, rho=C.rho() if C is not None else 1.0 / G.n * 0,
                n_clusters=C.k if C is not None else G.n)
    # exact projection (population fit) per regression estimator
    proj = {}
    for e in ests:
        if e in REG_NAMES:
            proj[e] = projection(e, G, O, sampler, spec.get("R_proj", 40), r_proj, Gf=Gf)
    # HT/Hajek exposure designs
    ht_krs = spec.get("ht_krs", [])
    eds = {}
    for kr in ht_krs:
        eds[kr] = E.ExposureDesign(G, p, kr, cluster=C, sampler=sampler, B=spec.get("mc_B", 2000), rng=r_clu)
    rows = []
    for r in range(spec.get("R", 20)):
        z = sampler(r_assign)
        y = O.y(z)
        row = dict(base, r=r)
        for e in ests:
            if e == "DM":
                row["tau_DM"] = E.dm(z, y)
            elif e in REG_NAMES:
                o = E.reg_ols(e, Gf, z, y, m, K=K, want_se=(e in se_for), pown=getattr(sampler, "last_p", None), Kx=kx)
                row[f"tau_{e}"] = o["tau"]
                if e in ("Q", "Qp") and "coef_se_hac" in o:      # curvature coefficient of the exposure response (idea rule)
                    row[f"curv_{e}"], row[f"se_curv_{e}"] = 2 * float(o["beta"][3]), 2 * float(o["coef_se_hac"][3])
                if e in se_for:
                    for k_ in ("se_iid", "se_hc", "se_hac", "L") + tuple(f"se_{nm}" for nm in kx):
                        if k_ in o:
                            row[f"{k_}_{e}"] = o[k_]
                    if e in ("Q", "Qp"):
                        for nm in kx:
                            row[f"se_curv_{nm}_{e}"] = 2 * float(o[f"coef_se_{nm}"][3])
                for j in spec.get("wald", {}).get(e, []):          # H10: coefficient j and its standard errors under each variance
                    row[f"b_{e}_{j}"] = float(o["beta"][j])
                    for nm in ("iid", "hc") + (("hac",) if K is not None else ()) + tuple(kx):
                        row[f"cse_{nm}_{e}_{j}"] = float(o[f"coef_se_{nm}"][j])
            elif e == "ML":
                row["tau_ML"] = E.reg_ml(Gf, z, y, seed=int(r_ml.integers(2**31)))
            elif e in ("GL", "GLS"):
                row[f"tau_{e}"], row[f"nsel_{e}"] = E.reg_select(Gf, z, y, r_ml, split=(e == "GLS"))
            elif e == "GNN":
                row["tau_GNN"] = E.reg_gnn(Gf, z, y, seed=int(r_ml.integers(2**31)))
            elif e == "GCN":
                row["tau_GCN"] = E.reg_gcn(Gf, z, y, seed=int(r_ml.integers(2**31)))
        if spec.get("gstats"):                   # how much of the exposure range the assignment reaches
            g1 = Gf.W @ z
            row.update(g1_sd=float(g1.std()), g1_q05=float(np.quantile(g1, 0.05)), g1_q95=float(np.quantile(g1, 0.95)),
                       g1_ge90=float((g1 >= 0.9).mean()), g1_le10=float((g1 <= 0.1).mean()),
                       g1_range=float(g1.max() - g1.min()), g12_corr=float(np.corrcoef(g1, Gf.W2op @ z)[0, 1]))
        if spec.get("diag"):
            for qg in (0.6, 0.75, 0.9):
                tot, _, _, parts = E.extrap_score_idea(Gf, z, y, p, qg)
                row[f"diagI_{qg}"] = tot
                for side, (e_, gap_, dist_) in zip(("hi", "lo"), parts):     # pieces of the (quadratic-scaling) score
                    row[f"diagE_{qg}_{side}"], row[f"diagG_{qg}_{side}"], row[f"diagD_{qg}_{side}"] = e_, gap_, dist_
            for q in spec.get("diag_q", [0.2]):
                B, shi, slo = E.extrap_validation(Gf, z, y, q)
                row[f"diag_B_{q}"], row[f"diag_shi_{q}"], row[f"diag_slo_{q}"] = B, shi, slo
        for kr, ed in eds.items():
            ht, haj, n1, n0 = E.ht_hajek(ed, z, y)
            row[f"tau_HT_{kr}"], row[f"tau_HAJ_{kr}"] = ht, haj
            row[f"nexp_{kr}"] = min(n1, n0)
        if spec.get("stag"):
            for (T, deg) in spec["stag"]:
                row[f"tau_STAG_{T}_{deg}"] = stag(G, O, T, deg, r_assign, fresh=spec.get("stag_fresh", 0.0))
        rows.append(row)
    for row in rows:
        for e, (tp, Lp) in proj.items():
            row[f"proj_{e}"], row[f"Lpop_{e}"] = tp, Lp
        row["tag"] = spec.get("tag", "")
    return rows


def run_task(args):
    spec, g = args
    t = time.time()
    rows = run_graph_rep(spec, g)
    for r in rows:
        r["sec"] = time.time() - t
        for k, v in spec.get("labels", {}).items():
            r[k] = v
    return rows
