"""H2' (mechanism test): is the regression-GATE bias under Bernoulli(p) randomisation the extrapolation error of the
best-fitting specification, evaluated at the exposure corners frac = 0 and frac = 1?

For a Bernoulli(p) design and an outcome Y = b z + gamma S(exposure) + noise (delta = 0), z is independent of the
neighbour fraction, so the population coefficient on z is b and the GATE estimate converges to
    b + gamma * [P(1) - P(0)],   P = best (population least-squares) polynomial in `frac` fitted to S,
over the exposure distribution the design actually generates (frac_i = Bin(d_i, p) / d_i, units pooled), with
P of degree 1 (reg_frac), 2 (reg_quad), 3 (reg_cubic). The predicted relative bias is gamma [P(1) - P(0) - 1] / tau.
It uses only the degree sequence of each graph instance, p and the outcome shape -- no simulated outcome.

Two independent computations of the prediction:
  exact : binomial pmf per distinct degree (shapes that depend on the unit's own exposure only: pow, sat, thresh);
  mc    : pooled OLS of the noiseless outcome on the estimator's own design matrix over M Bernoulli draws on the real
          graph (netgate.estimators), baseline mu = 0 and noise = 0; needed for `twohop` (which depends on the
          2-step exposure, omitted from reg_frac) and used for every shape as a check on `exact`.
Predictions are then compared with the observed per-instance bias (mean error over replicates / tau) in E3 (n and
degree sweeps, ER and SBM) and in E4 (Bernoulli p = 0.5 vs 0.2, seven graph families).

Usage: python code/analysis/mechanism.py   (reads results/E3.parquet, results/E4.parquet; writes
results/summary/MECH_*.csv)"""
import os, sys
import numpy as np
import pandas as pd
from scipy import stats
from scipy.stats import binom

HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "code"))
from netgate import graphs, outcomes, estimators as E
from netgate.outcomes import Outcome, shape_fn, exposure
from common import to_long

SHAPES = [("pow", 1.0), ("pow", 1.5), ("pow", 2.0), ("pow", 3.0), ("pow", 4.0), ("sat", None), ("thresh", None), ("twohop", None)]
SPEC_DEG = {"reg_frac": 1, "reg_quad": 2, "reg_cubic": 3}
BASE = dict(b=1.0, gamma=1.0, delta=0.0, sigma=1.0, cov_sd=0.0, comm_sd=0.0, smooth_sd=0.0)
TAU = 2.0


def outcome(shape, q):
    kw = dict(BASE, shape=shape)
    if q is not None:
        kw["q"] = q
    return Outcome(**kw)


def label(shape, q):
    return shape + (f"{q:.1f}" if shape == "pow" else "")


def exact_bias(deg, shape, q, p, polydeg):
    """Population relative bias of the degree-`polydeg` polynomial fit of S on frac under Bernoulli(p)."""
    o = outcome(shape, q)
    ds, cnt = np.unique(deg.astype(int), return_counts=True)
    F, Sv, Wt = [], [], []
    for d, nd in zip(ds, cnt):
        c = np.arange(d + 1)
        f = c / d
        S = shape_fn(o, type("G", (), dict(deg=np.full(d + 1, float(d))))(), f, c.astype(float), None)
        F.append(f); Sv.append(S); Wt.append(nd * binom.pmf(c, d, p))
    F, Sv, Wt = map(np.concatenate, (F, Sv, Wt))
    coef = np.polynomial.polynomial.polyfit(F, Sv, polydeg, w=np.sqrt(Wt))
    P = lambda x: np.polynomial.polynomial.polyval(x, coef)
    return (o.gamma * (P(1.0) - P(0.0) - 1.0)) / TAU


def mc_bias(g, specs, shapes, p, M=100, seed=5):
    """Large-sample limit of the estimators' bias on the real graph: pooled OLS over M Bernoulli(p) draws, noiseless."""
    rng = np.random.default_rng(seed)
    x0 = np.zeros(g.n)
    worlds = {label(*sh): outcomes.World(g, outcome(*sh), seed=1) for sh in shapes}
    rows = {k: [] for k in specs}
    Y = {k: [] for k in worlds}
    for m in range(M):
        z = (rng.random(g.n) < p).astype(float)
        f = E.feats(g, z, x0)
        for k in specs:
            rows[k].append(E.design_matrix(f, E.SPECS[k]))
        for k, w in worlds.items():
            Y[k].append(w.noiseless(z)[0])
    out = {}
    ones, zeros = np.ones(g.n), np.zeros(g.n)
    f1, f0 = E.feats(g, ones, x0), E.feats(g, zeros, x0)
    for k in specs:
        X = np.vstack(rows[k]); X1 = E.design_matrix(f1, E.SPECS[k]); X0 = E.design_matrix(f0, E.SPECS[k])
        for lab in worlds:
            y = np.concatenate(Y[lab])
            tau_hat, _, _ = E.ols_gate(X, y, X1, X0, want_se=False)
            out[(k, lab)] = (tau_hat - TAU) / TAU
    return out


def build(kind, n, deg, seed, **kw):
    """The graph as the experiments built it, without the Louvain step (not needed here)."""
    A0, blocks = graphs.make_synthetic(kind, n, deg, seed, **kw)
    A, keep = graphs._lcc(A0)
    import scipy.sparse as sp
    d = np.asarray(A.sum(1)).ravel()
    return graphs.GraphData(kind, A, d, sp.csr_matrix(sp.diags(1.0 / d) @ A), None, None, A.shape[0])


def observed(df, ests):
    L = to_long(df, ests)
    L["shape"] = L["o_shape"].astype(str) + np.where(L["o_shape"].eq("pow"), L["o_q"].round(1).astype(str), "")
    return L


def fit_line(x, y):
    r = stats.linregress(x, y)
    return r.slope, r.intercept, r.rvalue ** 2


def e3(out):
    df = pd.read_parquet(os.path.join(ROOT, "results", "E3.parquet"))
    ests = list(SPEC_DEG) + ["reg_2hop"]
    L = observed(df, ests)
    keys = ["g_sweep", "graph", "graph_seed", "n_nom", "g_deg_target", "g_K", "g_mix", "shape", "est"]
    inst = L.groupby(keys, dropna=False).agg(n=("n", "mean"), ext_dist=("ext_dist", "mean"), nrep=("err", "count"),
                                              obs=("relerr", "mean"), obs_sd=("relerr", "std")).reset_index()
    inst["obs_se"] = inst["obs_sd"] / np.sqrt(inst["nrep"])
    rows = []
    for (sw, gr, sd, nn, dd, K, mix), _ in inst.groupby(keys[:7], dropna=False):
        kw = {} if gr == "er" else dict(K=int(K), mix=float(mix))
        g = build(gr, int(nn), int(dd), int(sd), **kw)
        mc = mc_bias(g, ["reg_frac", "reg_quad", "reg_cubic", "reg_2hop"], SHAPES, 0.5)
        for sh in SHAPES:
            lab = label(*sh)
            for est in ["reg_frac", "reg_quad", "reg_cubic", "reg_2hop"]:
                ex = exact_bias(g.deg, *sh, 0.5, SPEC_DEG[est]) if (est in SPEC_DEG and sh[0] != "twohop") else np.nan
                rows.append(dict(g_sweep=sw, graph=gr, graph_seed=sd, n_nom=nn, g_deg_target=dd, g_K=K, g_mix=mix,
                                 shape=lab, est=est, pred_exact=ex, pred_mc=mc[(est, lab)], p=0.5))
    pred = pd.DataFrame(rows)
    m = inst.merge(pred, on=keys, how="inner")
    m["pred"] = m["pred_exact"].fillna(m["pred_mc"])
    m.to_csv(os.path.join(out, "MECH_E3_instances.csv"), index=False)
    return m


def summarise_e3(m, out):
    rows = []
    for (gr, sh, est), d in m.groupby(["graph", "shape", "est"]):
        s, a, r2 = fit_line(d["pred"], d["obs"])
        z = (d["obs"] - d["pred"]) / d["obs_se"]  # ~N(0,1) if the prediction is exact and the only source of bias
        r = dict(graph=gr, shape=sh, est=est, n_inst=len(d), mean_pred=d["pred"].mean(), mean_obs=d["obs"].mean(),
                 rmse_obs_minus_pred=float(np.sqrt(np.mean((d["obs"] - d["pred"]) ** 2))),
                 mean_obs_se=d["obs_se"].mean(), mean_z2=float(np.mean(z ** 2)), slope_obs_on_pred=s, intercept=a, r2_pred=r2,
                 mc_vs_exact_maxabs=float(np.nanmax(np.abs(d["pred_mc"] - d["pred_exact"]))) if d["pred_exact"].notna().any() else np.nan)
        # competing predictors of the observed bias: extrapolation distance and log degree (same instances)
        r["r2_ext"] = fit_line(d["ext_dist"], d["obs"])[2] if d["ext_dist"].std() > 0 else np.nan
        r["r2_logdeg_logn"] = float(np.nan)
        X = np.column_stack([np.ones(len(d)), np.log(d["g_deg_target"].astype(float)), np.log(d["n"])])
        if np.linalg.matrix_rank(X) == 3:
            beta = np.linalg.lstsq(X, d["obs"], rcond=None)[0]
            res = d["obs"] - X @ beta
            r["r2_logdeg_logn"] = 1 - res.var() / d["obs"].var() if d["obs"].var() > 0 else np.nan
        rows.append(r)
    S = pd.DataFrame(rows)
    S.to_csv(os.path.join(out, "MECH_E3_summary.csv"), index=False)
    # slope in log degree and log n: predicted versus observed (deg sweep / n sweep)
    rows = []
    for (sw, gr, sh, est), d in m.groupby(["g_sweep", "graph", "shape", "est"]):
        x = np.log(d["g_deg_target"].astype(float)) if sw == "deg" else np.log(d["n"])
        if np.ptp(x) == 0:
            continue
        ro, rp = stats.linregress(x, d["obs"]), stats.linregress(x, d["pred"])
        rows.append(dict(sweep=sw, graph=gr, shape=sh, est=est, slope_obs=ro.slope, se_obs=ro.stderr, slope_pred=rp.slope))
    pd.DataFrame(rows).to_csv(os.path.join(out, "MECH_E3_slopes.csv"), index=False)
    return S


def e4(out):
    df = pd.read_parquet(os.path.join(ROOT, "results", "E4.parquet"))
    df = df[df["design"].isin(["bern_0.5", "bern_0.2"])]
    ests = ["reg_frac", "reg_quad"]
    L = observed(df, ests)
    L["p"] = L["design"].str.split("_").str[1].astype(float)
    keys = ["graph", "graph_seed", "g_K", "g_mix", "g_beta", "shape", "est", "p"]
    inst = L.groupby(keys, dropna=False).agg(n=("n", "mean"), nrep=("err", "count"), obs=("relerr", "mean"),
                                              obs_sd=("relerr", "std")).reset_index()
    inst["obs_se"] = inst["obs_sd"] / np.sqrt(inst["nrep"])
    shapes4 = [("frac", None), ("sat", None), ("pow3", None), ("twohop", None)]  # E4 labels its cubic outcome `pow3`
    rows = []
    for (gr, sd, K, mix, beta), _ in inst.groupby(keys[:5], dropna=False):
        kw = {}
        if gr == "sbm": kw = dict(K=int(K), mix=float(mix))
        if gr == "ws": kw = dict(beta=float(beta))
        g = build(gr, 2000, 10, int(sd), **kw)
        for p in (0.5, 0.2):
            mc = mc_bias(g, ["reg_frac", "reg_quad"], shapes4, p)
            for sh in shapes4:
                lab = label(*sh)
                for est in ests:
                    ex = exact_bias(g.deg, *sh, p, SPEC_DEG[est]) if sh[0] not in ("twohop",) else np.nan
                    rows.append(dict(graph=gr, graph_seed=sd, g_K=K, g_mix=mix, g_beta=beta, shape=lab, est=est, p=p,
                                     pred_exact=ex, pred_mc=mc[(est, lab)]))
    pred = pd.DataFrame(rows)
    m = inst.merge(pred, on=keys, how="inner")
    m["pred"] = m["pred_exact"].fillna(m["pred_mc"])
    m.to_csv(os.path.join(out, "MECH_E4_instances.csv"), index=False)
    # graph-family cell level: mean over the 5 graph instances
    g = m.assign(fam=m["graph"] + np.where(m["graph"].eq("sbm"), "_mix" + m["g_mix"].astype(str), "")).groupby(
        ["fam", "shape", "est", "p"]).agg(obs=("obs", "mean"), pred=("pred", "mean"), obs_se=("obs_se", lambda s: np.sqrt((s ** 2).sum()) / len(s))).reset_index()
    g.to_csv(os.path.join(out, "MECH_E4_cells.csv"), index=False)
    rows = []
    for (sh, est), d in m.groupby(["shape", "est"]):
        for p, dp in d.groupby("p"):
            s, a, r2 = fit_line(dp["pred"], dp["obs"]) if dp["pred"].std() > 0 else (np.nan, np.nan, np.nan)
            rows.append(dict(shape=sh, est=est, p=p, n_inst=len(dp), mean_pred=dp["pred"].mean(), mean_obs=dp["obs"].mean(),
                             rmse=float(np.sqrt(np.mean((dp["obs"] - dp["pred"]) ** 2))), slope_obs_on_pred=s, r2=r2))
        # ratio p=0.2 vs 0.5 of mean bias
    S = pd.DataFrame(rows)
    S.to_csv(os.path.join(out, "MECH_E4_summary.csv"), index=False)
    return m, S


if __name__ == "__main__":
    out = os.path.join(ROOT, "results", "summary"); os.makedirs(out, exist_ok=True)
    which = sys.argv[1:] or ["e3", "e4"]
    if "e3" in which:
        m = e3(out); print(summarise_e3(m, out).round(3).to_string())
    if "sum3" in which:  # re-summarise from the saved instance table
        m = pd.read_csv(os.path.join(out, "MECH_E3_instances.csv")); print(summarise_e3(m, out).round(3).to_string())
    if "e4" in which:
        m, S = e4(out); print(S.round(3).to_string())
