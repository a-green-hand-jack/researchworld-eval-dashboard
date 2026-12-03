"""Run one world: for each design, R replications; per replication one treatment draw, shared eps, all DGPs, all estimators."""
import os, sys, json, hashlib, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
import pandas as pd
import scipy.sparse as sp
from . import dgp as D, estimators as E

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "results", "raw")


def code_revision():
    h = hashlib.sha256()
    for f in sorted(os.listdir(HERE)):
        if f.endswith(".py"): h.update(open(os.path.join(HERE, f), "rb").read())
    return h.hexdigest()[:12]


def stable_int(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def design_info(w, design):
    """cluster id array (units for cluster draw) and log exposure probabilities for the Hajek estimator."""
    n = w.n; p = design["p"]
    if design["kind"] in ("bernoulli", "dose"):
        cid = np.arange(n)
    else:
        cid = w.clusters
    K = int(cid.max() + 1)
    C = sp.csr_matrix((np.ones(n), (np.arange(n), cid)), shape=(n, K))
    B = w.Aobs + sp.identity(n, format="csr")
    M = (B @ C); M.data[:] = 1.0
    m = np.asarray(M.sum(1)).ravel()
    lp1 = m * np.log(p); lp0 = m * np.log(1 - p)
    # fraction of edges (observed graph) within clusters
    U = sp.triu(w.Aobs, 1).tocoo()
    cut = float(np.mean(cid[U.row] != cid[U.col]))
    return cid, K, lp1, lp0, cut


def draw_z(design, cid, K, rng, w=None):
    p = design["p"]
    if design["kind"] == "dose":
        # cluster-level dose: each Louvain cluster draws its own treatment probability from a grid, units are then Bernoulli(dose)
        doses = np.asarray(design["doses"])
        pc = doses[rng.integers(0, len(doses), w.nclus)]
        return (rng.random(K) < pc[w.clusters]).astype(float)
    return (rng.random(K) < p).astype(float)[cid]


def run_world(job):
    spec, designs, dgps, R = job["spec"], job["designs"], job["dgps"], job["R"]
    name = job["name"]
    os.makedirs(OUT, exist_ok=True)
    fin = os.path.join(OUT, f"{name}.meta.json")
    if os.path.exists(fin): return name, "skipped"
    t0 = time.time()
    w = D.World(spec)
    F = E.Features(w)
    n = w.n
    taus = np.array([w.tau(f, r, rho) for (f, r, rho) in dgps])
    m = len(dgps)
    do = w.do
    rows = []; diag = []
    gbm_idx = [j for j, d in enumerate(dgps) if job.get("gbm") and d[0] in job["gbm"] and d[1] == 1.0]
    for di, design in enumerate(designs):
        cid, K, lp1, lp0, cut = design_info(w, design)
        G = sp.csr_matrix((np.ones(n), (cid, np.arange(n))), shape=(K, n))  # cluster indicator for cluster-robust se
        # for Bernoulli designs, cluster-robust SEs are computed by *Louvain communities* (dependence through community baselines)
        Gcl = sp.csr_matrix((np.ones(n), (w.clusters, np.arange(n))), shape=(w.nclus, n))
        for rep in range(R):
            rng = np.random.default_rng([stable_int(name, "z", di), rep])
            z = draw_z(design, cid, K, rng, w)
            erng = np.random.default_rng([stable_int(name, "eps", di), rep])
            eps = erng.normal(size=n) * w.sigma
            Y = np.column_stack([w.mu(z, f, r, rho) for (f, r, rho) in dgps]) + eps[:, None]
            g, c, g2 = F.expo(z)
            diag.append(dict(design=di, rep=rep, gmean=g.mean(), gsd=g.std(), frac_g90=float((g >= 0.9).mean()),
                             frac_g10=float((g <= 0.1).mean()), ptreated=z.mean(),
                             n_exp1=int(((z == 1) & (c == do)).sum()), n_exp0=int(((z == 0) & (c == 0)).sum())))
            def add(est_name, est, se_hc=None, se_cl=None, lev=None, sd=None):
                for j in range(m):
                    rows.append((di, rep, j, est_name, est[j], np.nan if se_hc is None else se_hc[j], np.nan if se_cl is None else se_cl[j],
                                 np.nan if lev is None else lev[j], np.nan if sd is None else sd[j]))
            # dm
            Xd = np.column_stack([np.ones(n), z])
            e, a, b, l, s = E.ols_all(Xd, Y, np.array([0.0, 1.0]), Gcl if design["kind"] in ("bernoulli", "dose") else G)
            add("dm", e, a, b, l, s)
            for nm in E.OLS_NAMES:
                X = F.X(nm, z, g, c, g2)
                e, a, b, l, s = E.ols_all(X, Y, F.models[nm], Gcl if design["kind"] in ("bernoulli", "dose") else G)
                add(nm, e, a, b, l, s)
            # hajek, full neighbourhood
            E1 = (z == 1) & (c == do); E0 = (z == 0) & (c == 0)
            add("hajek", E.hajek(Y, E1, E0, lp1, lp0) if design["kind"] != "dose" else np.full(m, np.nan))
            if job.get("oracle"):
                eo = np.full(m, np.nan); se_o = np.full(m, np.nan); lev_o = np.full(m, np.nan); sd_o = np.full(m, np.nan)
                for j, (f, r_, rho_) in enumerate(dgps):
                    sf = D.oracle_feature(f)
                    if sf is None: continue
                    Xo = np.column_stack([np.ones(n), z, sf(g, c / F.dbar, g2)])
                    co = np.array([0.0, 1.0, float(np.mean(sf(np.ones(n), F.do / F.dbar, np.ones(n))))])
                    e_, a_, b_, l_, s_ = E.ols_all(Xo, Y[:, [j]], co, Gcl if design["kind"] in ("bernoulli", "dose") else G)
                    eo[j], se_o[j], lev_o[j], sd_o[j] = e_[0], a_[0], l_[0], s_[0]
                add("oracle", eo, se_o, None, lev_o, sd_o)
            # ridge on dictionary
            Dm = F.dictionary(z, g, c, g2)
            mu_, sd_ = Dm.mean(0), Dm.std(0) + 1e-12
            Ds = (Dm - mu_) / sd_
            from sklearn.linear_model import RidgeCV
            rc = RidgeCV(alphas=np.logspace(-3, 3, 13), alpha_per_target=True).fit(Ds, Y)
            one, zero = np.ones(n), np.zeros(n)
            D1 = (F.dictionary(one, one, F.do / F.dbar, one) - mu_) / sd_
            D0 = (F.dictionary(zero, zero, zero, zero) - mu_) / sd_
            add("ridge", np.atleast_1d((rc.predict(D1) - rc.predict(D0)).mean(0)))
            if gbm_idx:
                from sklearn.ensemble import HistGradientBoostingRegressor as H
                Fz = np.column_stack([z, g, g2, F.ld]); F1 = np.column_stack([one, one, one, F.ld]); F0 = np.column_stack([zero, zero, zero, F.ld])
                eg = np.full(m, np.nan)
                for j in gbm_idx:
                    mdl = H(max_iter=100, random_state=0).fit(Fz, Y[:, j])
                    eg[j] = (mdl.predict(F1) - mdl.predict(F0)).mean()
                add("gbm", eg)
    cols = ["design", "rep", "dgp", "estimator", "est", "se_hc", "se_cl", "lev", "sd_res"]
    df = pd.DataFrame(rows, columns=cols)
    df.insert(0, "world", name)
    df.to_csv(os.path.join(OUT, f"{name}.csv.gz"), index=False)
    pd.DataFrame(diag).to_csv(os.path.join(OUT, f"{name}.diag.csv.gz"), index=False)
    dinfo = []
    for di, design in enumerate(designs):
        cid, K, lp1, lp0, cut = design_info(w, design)
        dinfo.append(dict(design=design, n_units_randomised=K, cut_fraction=cut))
    meta = dict(name=name, spec=spec, designs=designs, dgps=dgps, taus=list(taus), R=R, n=n, n_edges=int(w.A.nnz // 2),
                mean_degree=float(w.d.mean()), harmonic_degree=float(1 / np.mean(1 / np.maximum(w.d, 1))),
                mean_degree_obs=float(w.do.mean()), harmonic_degree_obs=float(1 / np.mean(1 / np.maximum(w.do, 1))),
                n_clusters=w.nclus, graph_id=w.gid, design_info=dinfo, code_revision=code_revision(),
                seed_scheme="z: SeedSequence([sha(name|z|design_index)[:8], rep]); eps likewise; world: [spec.seed,{1,2,3}]; shared z and eps across dgps/estimators",
                seconds=time.time() - t0, sigma=w.sigma)
    json.dump(meta, open(fin, "w"), indent=1)
    return name, f"done {time.time()-t0:.0f}s"


def run_all(jobs, procs=4):
    import multiprocessing as mp
    jobs = sorted(jobs, key=lambda j: -j.get("cost", 1))
    with mp.get_context("fork").Pool(procs) as pool:
        for nm, st in pool.imap_unordered(run_world, jobs):
            print(nm, st, flush=True)
