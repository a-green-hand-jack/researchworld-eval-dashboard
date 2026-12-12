"""Simulation runner: one 'cell' = (graph, design, mechanism, noise) with R design-based replicates; all
estimators see the same assignments and the same noise (common random numbers)."""
import zlib
import numpy as np
import scipy.sparse as sp
from . import graphs, designs, mechanisms, intervals, learners, estimators as est
from .mechanisms import Ctx, Mechanism, draw_noise

ALL_EST = ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_lin_s", "OLS_eng", "OLS_poly3", "Ridge_eng", "Ridge_poly3",
           "Oracle", "Eich1"]


def crc(*parts):
    return zlib.crc32("|".join(str(p) for p in parts).encode())


class Cache:
    """Per-process cache of graphs, clusterings and exposure probabilities."""

    def __init__(self):
        self.graph, self.clus, self.pi = {}, {}, {}

    def get_graph(self, gcfg):
        key = repr(sorted(gcfg.items()))
        if key not in self.graph:
            kw = {k: v for k, v in gcfg.items() if k not in ("kind", "seed")}
            A, info = graphs.make_graph(gcfg["kind"], gcfg.get("seed", 0), **kw)
            self.graph[key] = (A, info, Ctx(A))
        return key, self.graph[key]

    def gstats(self, gkey):
        A, info, ctx = self.graph[gkey]
        if "_stats" not in info:
            info["_stats"] = graphs.graph_stats(A)
        return info["_stats"]

    def get_clusters(self, gkey, method, k=None, seed=0):
        key = (gkey, method, k, seed)
        if key not in self.clus:
            A, info, _ = self.graph[gkey]
            self.clus[key] = graphs.cluster_graph(A, method, seed=seed, k=k, planted=info.get("planted"))
        return self.clus[key]


def build_design(dcfg, A, info, cache, gkey):
    t = dcfg["type"]
    n = A.shape[0]
    if t == "bern":
        return designs.Bernoulli(n, dcfg.get("p", 0.5))
    method = dcfg.get("clustering", "louvain")
    lab = cache.get_clusters(gkey, method, k=dcfg.get("k"), seed=dcfg.get("cseed", 0))
    tag = f"{t}-{method}"
    if t == "gcr":
        return designs.GCR(lab, dcfg.get("q", 0.5), tag=tag)
    if t == "sat":
        return designs.Saturation(lab, dcfg.get("lo", 0.1), dcfg.get("hi", 0.9), tag=tag)
    raise ValueError(t)


def perturb_graph(A, obs, seed, labels=None):
    """Observed (wrong) graph. obs = dict(type, q|r|psi). Edge counts are relative to the true edge count m."""
    import networkx as nx
    rng = np.random.default_rng(seed)
    n = A.shape[0]
    U = sp.triu(A, 1).tocoo()
    m = U.nnz
    t = obs["type"]
    if t == "delete":
        keep = rng.random(m) >= obs["q"]
        r_, c_ = U.row[keep], U.col[keep]
    elif t in ("add", "comm_add"):
        k = int(round(obs["r"] * m))
        r_, c_ = [U.row], [U.col]
        added = 0
        while added < k:
            need = int((k - added) * 1.3) + 10
            a = rng.integers(0, n, need)
            if t == "add":
                b = rng.integers(0, n, need)
            else:  # partner drawn from the same cluster
                b = np.empty(need, dtype=int)
                order = np.argsort(labels, kind="stable")
                starts = np.searchsorted(labels[order], np.arange(labels.max() + 2))
                for j, ai in enumerate(a):
                    c = labels[ai]
                    b[j] = order[rng.integers(starts[c], starts[c + 1])]
            ok = a != b
            a, b = a[ok][: k - added], b[ok][: k - added]
            r_.append(a)
            c_.append(b)
            added += len(a)
        r_, c_ = np.concatenate(r_), np.concatenate(c_)
    elif t == "rewire":
        G = nx.from_scipy_sparse_array(A)
        nsw = int(obs["psi"] * m)
        if nsw > 0:
            nx.double_edge_swap(G, nswap=nsw, max_tries=nsw * 100, seed=int(rng.integers(2**31)))
        B = nx.to_scipy_sparse_array(G, format="csr", nodelist=range(n))
        return sp.csr_matrix(B)
    else:
        raise ValueError(t)
    B = sp.coo_matrix((np.ones(len(r_)), (r_, c_)), shape=(n, n)).tocsr()
    B = B + B.T
    B.data[:] = 1.0
    B.setdiag(0)
    B.eliminate_zeros()
    return B


def run_cell(cfg, cache, estimators=None, want_se=True, boot=None):
    """cfg: dict(graph=..., design=..., mech=..., sigma, rho, R, seed). Returns dict of arrays."""
    estimators = estimators or ALL_EST
    gkey, (A, info, ctx) = cache.get_graph(cfg["graph"])
    n = ctx.n
    design = build_design(cfg["design"], A, info, cache, gkey)
    mech = Mechanism(**cfg["mech"], seed=crc(gkey, "mech")).bind(ctx)
    A_true, ctx_true = A, ctx
    if "obs" in cfg:
        lab_o = cache.get_clusters(gkey, cfg["obs"].get("cl", "louvain"))
        A = perturb_graph(A_true, cfg["obs"], seed=crc(gkey, repr(sorted(cfg["obs"].items()))), labels=lab_o)
        ctx = Ctx(A)  # estimator-side (observed) graph; mechanism and truth use ctx_true
        mech.ctx_est = ctx
    truth = mech.truth()
    sigma, rho, R = cfg.get("sigma", 1.0), cfg.get("rho", 0.0), cfg["R"]
    B = int(max(5, min(R, 3e6 / (n * 10))))
    clus_C = None
    if design.clusters is not None and want_se:
        lab = design.clusters
        clus_C = sp.csr_matrix((np.ones(n), (np.arange(n), lab)), shape=(n, lab.max() + 1))
    elif want_se:
        lab = cache.get_clusters(gkey, "louvain")
        clus_C = sp.csr_matrix((np.ones(n), (np.arange(n), lab)), shape=(n, lab.max() + 1))
    # exposure probabilities for Hajek
    pk = (gkey, repr(sorted(cfg["design"].items())), repr(sorted(cfg.get("obs", {}).items())))
    if pk not in cache.pi:
        d1 = {}
        for th in (1.0, 0.75):
            d1[th] = design.exposure_prob(A, th)
        cache.pi[pk] = d1
    pis = cache.pi[pk]
    ones = ctx.exposures(np.ones(n))
    zeros = ctx.exposures(np.zeros(n))
    feat_cf = {}
    names_reg = {"OLS_lin_f": "lin_f", "OLS_lin_s": "lin_s", "OLS_eng": "eng", "OLS_poly3": "poly3", "Oracle": "oracle",
                 "Ridge_eng": "eng", "Ridge_poly3": "poly3", "Lasso_pool": "eng_int"}
    for e, fs in names_reg.items():
        if e in estimators:
            feat_cf[e] = (est.feature_matrix(fs, ones, ctx, mech), est.feature_matrix(fs, zeros, ctx, mech))
    out = {e: {} for e in estimators}
    ysd = []
    for b0 in range(0, R, B):
        nb = min(B, R - b0)
        rng_a = np.random.default_rng([crc(gkey, repr(sorted(cfg["design"].items())), "assign"), b0])
        rng_n = np.random.default_rng([crc(gkey, "noise", sigma, rho), b0])
        Z = design.draw(nb, rng_a)
        eps = draw_noise(ctx_true, nb, sigma, rho, rng_n)
        Y = mech.mu(Z) + eps
        ysd.append(Y.std(0))
        E = ctx.exposures(Z)
        res = {}
        if "DM" in estimators:
            res["DM"] = est.dm(Z, Y)
        if "Hajek1" in estimators:
            res["Hajek1"] = est.hajek(E, Y, *pis[1.0], 1.0)
        if "Hajek75" in estimators:
            p = pis[0.75]
            if not np.isnan(p[0]).any():
                res["Hajek75"] = est.hajek(E, Y, *p, 0.75)
            else:
                res["Hajek75"] = dict(tau1=np.full(nb, np.nan), tau0=np.full(nb, np.nan))
        if "Eich1" in estimators:
            pb = cfg["design"].get("p", 0.5)
            if cfg["design"]["type"] == "bern":
                r = est.eichhorn1(ctx, Z, Y, pb)
                res["Eich1"] = dict(tau=r["tau"], tau1=r["tau1"], tau0=r["tau0"])
            else:
                res["Eich1"] = dict(tau1=np.full(nb, np.nan), tau0=np.full(nb, np.nan), tau=np.full(nb, np.nan))
        for e, fs in names_reg.items():
            if e not in estimators:
                continue
            X = est.feature_matrix(fs, E, ctx, mech)
            X1, X0 = feat_cf[e]
            if e.startswith("Ridge"):
                res[e] = est.ridge_loo_estimators(X, Y, X1, X0)
            elif e == "Lasso_pool":
                res[e] = est.lasso_pool(X, Y, X1, X0)
            else:
                res[e] = est.linear_estimators(X, Y, X1, X0, clus_C, want_se=want_se)
                if boot and e in boot["est"]:
                    c = X1.mean(0)[:, 0] - X0.mean(0)[:, 0]
                    lab_b = design.clusters if design.clusters is not None else cache.get_clusters(gkey, "louvain")
                    rng_b = np.random.default_rng([crc(gkey, "boot", e), b0])
                    cols = {k: np.empty(nb) for k in ("u_lo", "u_hi", "u_se", "c_lo", "c_hi", "c_se")}
                    for r in range(nb):
                        lo, hi, se_ = intervals.boot_ci(X[:, :, r], Y[:, r], c, intervals.unit_weights(n, boot["B"], rng_b))
                        cols["u_lo"][r], cols["u_hi"][r], cols["u_se"][r] = lo, hi, se_
                        lo, hi, se_ = intervals.boot_ci(X[:, :, r], Y[:, r], c, intervals.cluster_weights(lab_b, boot["B"], rng_b))
                        cols["c_lo"][r], cols["c_hi"][r], cols["c_se"][r] = lo, hi, se_
                    res[e].update(cols)
        for e in estimators:
            if e in ("GBM_eng", "RF_eng", "GBM_raw", "RF_raw", "GCN", "SAGE"):
                res[e] = learners.run_learner(e, ctx, Z, Y, E, seed=crc(gkey, e, b0) % 100000)
        for e, r in res.items():
            for k, v in r.items():
                out[e].setdefault(k, []).append(v)
    for e in out:
        for k in out[e]:
            out[e][k] = np.concatenate(out[e][k])
        if "tau" not in out[e] and "tau1" in out[e]:
            out[e]["tau"] = out[e]["tau1"] - out[e]["tau0"]
    meta = dict(truth=truth, ysd=float(np.concatenate(ysd).mean()), n=n, scores=design_scores(ctx, design, mech),
                gstats=cache.gstats(gkey))
    return dict(est=out, meta=meta)


def design_scores(ctx, design, mech, ndraw=30, seed=0):
    """Design-only quantities (no outcomes): counterfactual leverage L = c' (E[X'X]/n)^-1 c of the (z,f) and engineered
    feature sets (Var(tau_hat) = sigma^2 L / n for an OLS fit with iid noise) and the standardised extrapolation
    distance of the all-treated / all-control points in exposure f."""
    rng = np.random.default_rng([seed, 99])
    n = ctx.n
    Z = design.draw(ndraw, rng)
    E = ctx.exposures(Z)
    ones, zeros = ctx.exposures(np.ones(n)), ctx.exposures(np.zeros(n))
    out = {}
    for name in ("lin_f", "eng"):
        X = est.feature_matrix(name, E, ctx, mech)
        X1, X0 = est.feature_matrix(name, ones, ctx, mech), est.feature_matrix(name, zeros, ctx, mech)
        c = X1.mean(0)[:, 0] - X0.mean(0)[:, 0]
        M = np.einsum("nkr,nlr->kl", X, X) / (n * ndraw)
        out[f"L_{name}"] = float(c @ np.linalg.pinv(M, rcond=1e-10, hermitian=True) @ c)  # pinv: M is singular when features are collinear under the design (e.g. f == z)
    f = E["f"]
    m, sd = f.mean(), f.std()
    out["ext1"] = float((1 - m) / sd)
    out["ext0"] = float(m / sd)
    # unit-level: mean standardised distance, each unit relative to its own exposure spread
    fu_m, fu_sd = f.mean(1), np.maximum(f.std(1), 1e-9)
    out["ext1_unit"] = float(((1 - fu_m) / fu_sd).mean())
    return out


def summarise(res, cfg, alpha=0.05):
    """Rows of metrics, one per estimator (and per interval type where available)."""
    t = res["meta"]["truth"]
    rows = []
    z = 1.959964
    for e, d in res["est"].items():
        tau = d["tau"]
        ok = np.isfinite(tau)
        err = tau[ok] - t["tau"]
        R = len(tau)
        row = dict(estimator=e, n_rep=R, **{f"sc_{k}": v for k, v in res["meta"]["scores"].items()},
                   **{f"g_{k}": v for k, v in res["meta"]["gstats"].items() if k != "n"}, n_def=int(ok.sum()), tau_true=t["tau"], tau1_true=t["tau1"], tau0_true=t["tau0"],
                   ysd=res["meta"]["ysd"], n=res["meta"]["n"])
        if ok.sum() >= 2:
            row.update(bias=err.mean(), sd=tau[ok].std(ddof=1), rmse=np.sqrt((err ** 2).mean()),
                       bias_se=err.std(ddof=1) / np.sqrt(ok.sum()))
            row["rmse_se"] = (err ** 2).std(ddof=1) / (2 * np.sqrt(ok.sum()) * max(row["rmse"], 1e-12))
            if abs(t["tau"]) > 1e-9:
                row["sign_ok"] = float((np.sign(tau[ok]) == np.sign(t["tau"])).mean())
            e1 = d["tau1"][ok] - t["tau1"]
            e0 = d["tau0"][ok] - t["tau0"]
            row.update(bias1=np.nanmean(e1) if np.isfinite(e1).any() else np.nan,
                       bias0=np.nanmean(e0) if np.isfinite(e0).any() else np.nan,
                       sd1=np.nanstd(d["tau1"][ok]) if np.isfinite(e1).any() else np.nan,
                       sd0=np.nanstd(d["tau0"][ok]) if np.isfinite(e0).any() else np.nan)
        for sname in ("se_hc", "se_cl"):
            if sname in d:
                se = d[sname]
                row[f"cover_{sname}"] = float((np.abs(tau - t["tau"]) <= z * se).mean())
                row[f"width_{sname}"] = float((2 * z * se).mean())
                row[f"se_mean_{sname}"] = float(se.mean())
        for pre in ("u", "c"):
            if f"{pre}_lo" in d:
                row[f"cover_boot_{pre}"] = float(((d[f"{pre}_lo"] <= t["tau"]) & (t["tau"] <= d[f"{pre}_hi"])).mean())
                row[f"width_boot_{pre}"] = float((d[f"{pre}_hi"] - d[f"{pre}_lo"]).mean())
        for k in ("lam", "nsel"):
            if k in d:
                row[f"mean_{k}"] = float(np.mean(d[k]))
        rows.append(row)
    return rows
