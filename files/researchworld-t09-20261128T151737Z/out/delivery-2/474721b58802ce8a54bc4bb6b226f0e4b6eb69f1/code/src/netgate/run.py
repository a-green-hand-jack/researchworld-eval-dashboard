"""Cell runner: one cell = (graph spec, response, design, estimator list) x graph draws x assignment replicates.
Each replicate redraws the assignment only; all estimators see the same (z, y) (paired). Output is wide: one row per
(graph draw, replicate)."""
from __future__ import annotations
import json, time, zlib
import numpy as np
import pandas as pd
from . import graphs, outcomes, designs, estimators as E, theory as T

OLS_NAMES = {"L": "L", "Lc": "Lc", "Q": "Q", "C3": "C3", "G": "G"}


def seed_of(*parts):
    return zlib.crc32(json.dumps(parts, sort_keys=True, default=str).encode()) & 0x7FFFFFFF


def build(spec, gi):
    gs = spec["graph"]
    gseed = spec.get("seed", 0) * 1000 + gi
    g = graphs.make(gs, gseed)
    om = outcomes.OutcomeModel(g, seed=gseed, **spec.get("resp", {}))
    des_spec = spec.get("design", dict(type="bern", p=0.5))
    if des_spec["type"] == "bern":
        des = designs.bernoulli(g.n, des_spec["p"])
    elif des_spec["type"] == "gcr":
        des = designs.gcr(g, des_spec["p"], des_spec.get("res", 1.0), seed=gseed)
    elif des_spec["type"] == "cbern":
        des = designs.cluster_p(g, des_spec["a"], des_spec["b"], des_spec.get("res", 1.0), seed=gseed)
    elif des_spec["type"] == "ctwo":
        des = designs.cluster_p2(g, des_spec["a"], des_spec["b"], des_spec.get("res", 1.0), seed=gseed)
    else:
        raise ValueError(des_spec)
    gobs = g
    if spec.get("obs_rewire", 0) > 0:
        gobs = graphs.perturb(g, spec["obs_rewire"], np.random.default_rng(gseed + 5))
    ctx = E.Ctx(gobs, des, om, seed=gseed, ht_R=spec.get("ht_R", 2000))
    return g, om, des, ctx


def run_panel_draw(spec, gi):
    """H9 (tangent averaging): T-period panels. `panel` = dict(kind, T, p, lo, hi). Every period yields a full assignment z_t and
    outcome y_t = y(z_t) (potential outcomes fixed, no carry-over); the regression pools all periods.
      stag      : staggered rollout, adoption time a_i ~ U{1..T}; interior periods t=1..T-1 with p_t = t/T (corners NOT observed).
      bern_rep  : T-1 independent Bernoulli(p) periods (matched number of measurements).
      bern_pvar : T-1 independent Bernoulli periods with p_t = t/T (same p path as stag, independent draws).
      bern_one  : a single Bernoulli(p) period (the usual experiment, 1 measurement per unit)."""
    g, om, des, ctx = build(spec, gi)
    pn = spec["panel"]
    T = pn["T"]
    rng = np.random.default_rng(seed_of(spec["cell"], gi, "panel"))
    names = spec["est"]
    rows = []
    for rep in range(spec["R"]):
        zs = []
        if pn["kind"] == "stag":
            a = rng.integers(1, T + 1, g.n)
            zs = [(a <= t).astype(float) for t in range(1, T)]
        elif pn["kind"] == "bern_rep":
            zs = [(rng.random(g.n) < pn["p"]).astype(float) for _ in range(T - 1)]
        elif pn["kind"] == "bern_pvar":
            zs = [(rng.random(g.n) < t / T).astype(float) for t in range(1, T)]
        elif pn["kind"] == "bern_one":
            zs = [(rng.random(g.n) < pn["p"]).astype(float)]
        elif pn["kind"] == "bern_two":     # H9' comparator: pooled two-period Bernoulli(p1), Bernoulli(p2) (extra measurement per unit)
            zs = [(rng.random(g.n) < q).astype(float) for q in pn["ps"]]
        elif pn["kind"] == "bern_het":     # one period, node-specific p_i ~ U(lo, hi) redrawn each replicate
            pi = rng.uniform(pn["lo"], pn["hi"], g.n)
            zs = [(rng.random(g.n) < pi).astype(float)]
        ys = [om.y(z) for z in zs]
        row = dict(cell=spec["cell"], gi=gi, rep=rep, tau=om.tau, nper=len(zs))
        for nm in names:
            if nm in OLS_NAMES:
                X = np.vstack([E.design_matrix(ctx, nm, ctx.expo(z)) for z in zs])
                X1 = E.design_matrix(ctx, nm, ctx.corner(1)); X0 = E.design_matrix(ctx, nm, ctx.corner(0))
                r = E.ols_gate(X, np.concatenate(ys), X1, X0, True)
                row[nm] = r["est"]; row[f"lev_{nm}"] = r["lev"]
            elif nm in ("TAN", "TANs"):
                # post hoc (deviation 10): per-period REG-L fit, i.e. the local tangent of h at the period's p_t extrapolated to the
                # corners, averaged over periods. TAN = mean over the periods; TANs = sum / T (trapezoid weights of the p grid t/T).
                ests = []
                for z, y in zip(zs, ys):
                    X = E.design_matrix(ctx, "L", ctx.expo(z))
                    X1 = E.design_matrix(ctx, "L", ctx.corner(1)); X0 = E.design_matrix(ctx, "L", ctx.corner(0))
                    ests.append(E.ols_gate(X, y, X1, X0, False)["est"])
                row[nm] = float(np.mean(ests)) if nm == "TAN" else float(np.sum(ests) / T)
            elif nm == "O":
                if om.has_par:
                    from scipy.optimize import minimize_scalar
                    lo, hi = (-8.0, 8.0) if om.kind == "exp" else (0.15, 4.0)
                    Y = np.concatenate(ys)
                    def sse(par):
                        X = np.vstack([om.oracle_phi(z, par) for z in zs])
                        G, b = E._solve(X, Y); r_ = Y - X @ b
                        return float(r_ @ r_)
                    grid = np.linspace(lo, hi, 9); vals = [sse(q) for q in grid]; j = int(np.argmin(vals))
                    par = minimize_scalar(sse, bounds=(grid[max(j - 1, 0)], grid[min(j + 1, 8)]), method="bounded",
                                          options=dict(xatol=1e-3)).x
                else:
                    par = None
                X = np.vstack([om.oracle_phi(z, par) for z in zs])
                r = E.ols_gate(X, np.concatenate(ys), om.oracle_phi(ctx.ones, par), om.oracle_phi(ctx.zeros, par), True)
                row["O"] = r["est"]; row["lev_O"] = r["lev"]
        rows.append(row)
    df = pd.DataFrame(rows)
    gs = dict(cell=spec["cell"], gi=gi, n=g.n, dmean=g.deg.mean(), dharm=1 / np.mean(1 / g.deg), dmax=g.deg.max(), tau=om.tau,
              cut=np.nan, K=g.n)
    return df, pd.DataFrame([gs]), pd.DataFrame()


def run_graph_draw(spec, gi):
    if "panel" in spec:
        return run_panel_draw(spec, gi)
    g, om, des, ctx = build(spec, gi)
    names = spec["est"]
    ci = set(spec.get("ci", []))
    B = spec.get("boot_B", 100)
    blocks = None
    if ci & {"boot"} or spec.get("boot", False):
        _, blocks = np.unique(graphs.louvain_comm(ctx.graph, 1.0, 0), return_inverse=True)
    if "CLR" in names or spec.get("boot_design_blocks"):      # added after the declaration: analysis clusters = the design's clusters (Louvain if Bernoulli)
        blocks = des.cl if des.K < ctx.n else np.unique(graphs.louvain_comm(ctx.graph, 1.0, 0), return_inverse=True)[1]
    rng = np.random.default_rng(seed_of(spec["cell"], gi, "rep"))
    rows = []
    for rep in range(spec["R"]):
        z = des.draw(rng)
        y = om.y(z)
        row = dict(cell=spec["cell"], gi=gi, rep=rep)
        for nm in names:
            if nm == "DM":
                row["DM"] = E.diff_in_means(ctx, z, y)["est"] if 0 < z.sum() < len(z) else np.nan
            elif nm in OLS_NAMES:
                r = E.reg_ols(ctx, z, y, nm, True)
                row[nm] = r["est"]; row[f"lev_{nm}"] = r["lev"]
                if nm in ci:
                    row[f"se_hc_{nm}"] = E.hc_se(r["X"], y, r["beta"], r["t"])
                    row[f"se_iid_{nm}"] = E.iid_se(r["X"], y, r["beta"], r["t"])
                if blocks is not None and f"boot_{nm}" in ci:
                    bs = E.block_boot(r["X"], y, r["t"], blocks, B, rng)
                    row[f"bq_lo_{nm}"], row[f"bq_hi_{nm}"] = np.percentile(bs, [2.5, 97.5])
                    row[f"se_boot_{nm}"] = bs.std(ddof=1)
            elif nm == "O":
                r = E.reg_oracle_nls(ctx, z, y, True)
                row["O"] = r["est"]; row["lev_O"] = r.get("lev", np.nan)
                if "par_hat" in r:
                    row["par_hat_O"] = r["par_hat"]
                if "O" in ci:
                    row["se_hc_O"] = E.hc_se(r["X"], y, r["beta"], r["t"])
                    row["se_iid_O"] = E.iid_se(r["X"], y, r["beta"], r["t"])
            elif nm.startswith("HT") or nm.startswith("HJ"):
                ex = nm[2:3] == "x"          # HJx25 / HTx25: exact (binomial) exposure probabilities, Bernoulli designs only
                kap = float(nm[2 + ex:]) / 100 if len(nm) > 2 + ex else 0.0
                r = E.ht_gate(ctx, z, y, kap, hajek=nm.startswith("HJ"), exact=ex)
                row[nm] = r["est"]
                row[f"nfull_{nm}"] = r["n_full"]; row[f"nnone_{nm}"] = r["n_none"]
            elif nm in ("DIAG", "CURV", "CLR"):
                pass
            elif nm in ("GBM", "RF"):
                row[nm] = E.reg_ml(ctx, z, y, nm.lower(), seed=rep)["est"]
            elif nm == "GCN1":
                row[nm] = E.reg_gcn(ctx, z, y, layers=1, seed=rep)["est"]
            elif nm == "GCN2":
                row[nm] = E.reg_gcn(ctx, z, y, layers=2, seed=rep)["est"]
            elif nm.startswith("SEL_"):      # SEL_<crit>[_split]
                parts = nm.split("_")
                r = E.reg_select(ctx, z, y, crit=parts[1], split=len(parts) > 2, seed=rep)
                row[nm] = r["est"]; row[f"nsel_{nm}"] = r["nsel"]
            else:
                raise ValueError(nm)
        if "DIAG" in names:
            from . import diag
            row.update(diag.diag_row(ctx, z, y, with_ml=spec.get("diag_ml", False), seed=rep))
        if "CURV" in names:
            from . import diag
            row.update(diag.curv_row(ctx, z, y))
        if "CLR" in names:
            from . import diag
            row.update(diag.clr_row(ctx, z, y, blocks, names))
        row["tau"] = om.tau
        row["frac_treated"] = z.mean()
        rows.append(row)
    df = pd.DataFrame(rows)
    # graph / design level statistics and theory
    deg = g.deg
    gs = dict(cell=spec["cell"], gi=gi, n=g.n, dmean=deg.mean(), dharm=1 / np.mean(1 / deg), dmax=deg.max(),
              tau=om.tau, cut=designs.edge_cut_fraction(g.A, des.cl), K=des.K)
    if spec.get("ht_pred"):       # H3': expected exposed-unit counts and potential-outcome variances (no estimator is run)
        from . import htpred
        gs.update(htpred.stats(deg, des.p, om, spec["ht_pred"]))
    th = []
    for f in spec.get("theory", []):
        t0 = time.time()
        if f.startswith("exact:") and des.K == g.n and om.kind in ("exp", "pow", "thresh") and om.w2 == 0 and not (om.hdir or om.hdeg):
            r = T.exact_bernoulli(ctx.deg, des.p, om.kind, om.par, om.beta, om.gamma, f[6:])
            r["bias_exact"] = r.pop("bias")
            r["feature"] = f
        elif f.startswith("mc:"):
            r = T.mc_projection(ctx, om, f[3:], R=spec.get("theory_R", 400), seed=gi + 11)
            r["feature"] = f
        elif f.startswith("mcb:"):      # second, independent Monte Carlo of the same projection (its spread is the MC error of the prediction)
            r = T.mc_projection(ctx, om, f[4:], R=spec.get("theory_R", 400), seed=gi + 211)
            r["feature"] = f
        else:
            continue
        r = {k: v for k, v in r.items() if k not in ("theta", "mean_S")}
        r.update(cell=spec["cell"], gi=gi, theory_sec=time.time() - t0)
        th.append(r)
    return df, pd.DataFrame([gs]), pd.DataFrame(th)


def run_cell(spec):
    dfs, gss, ths = [], [], []
    for gi in range(spec.get("ngraphs", 1)):
        a, b, c = run_graph_draw(spec, gi)
        dfs.append(a); gss.append(b); ths.append(c)
    meta = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in spec.items() if k != "est"}
    return pd.concat(dfs), pd.concat(gss), pd.concat(ths)
