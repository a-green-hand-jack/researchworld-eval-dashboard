"""E14 (learner penalty in n) and E15 (E9 crossings at mean degree 5 and 20), request story-repo#7 items 3 and 4.
E14: log RMSE ratio of GBM_raw / RF_eng / GBM_eng / OLS_poly3 / Oracle to OLS_lin_f by (graph, mechanism, n), paired by replicate (raw npz), percentile bootstrap
over replicates (B = 2000). E15: the two-term model and crossing rule of a13_scale.py applied to each degree separately."""
import numpy as np, pandas as pd, os, sys
from scipy.optimize import nnls
from common import load, load_raw, map_class, mech_label, save, RES, OUT

pd.set_option("display.width", 250)
rng = np.random.default_rng(0)
B = 2000

# ---------------- E14 (rules fixed in Outline r13, story-repo#11, before the complete E14 output was read)
# paired log ratio of the learner to OLS_lin_f and to OLS_poly3 at each n per (graph, mechanism); slope of the log ratio in log n with a percentile
# bootstrap interval (replicates resampled independently at each n; the two estimators share replicate indices). "Falls with n" only where the slope
# interval is entirely below 0 in both ER and SBM, "rises" if entirely above 0 in both; otherwise "undecided at this R".
d = load("e14")
d["mech"] = mech_label(d)
raw = load_raw("e14")
# original references first with the original generator, then the Oracle with its own (story-repo#13 / experiment-repo#13: re-analysis, no new run), so that
# the bootstrap draws behind every earlier E14 number are unchanged
rows, sl = [], []
for REFS, seed in ((("OLS_lin_f", "OLS_poly3"), 0), (("Oracle",), 1)):
    rng = np.random.default_rng(seed)
    for (gk, mech), g in d.groupby(["graph_kind", "mech"]):
        cells = g.groupby("graph_n").cell.first().sort_index()
        for ref in REFS:
            for est in ("GBM_raw", "RF_eng", "GBM_eng", "OLS_poly3", "Oracle", "DM"):
                if est == ref:
                    continue
                ln, boots = [], []
                for n, cell in cells.items():
                    tau = float(g[g.cell == cell].tau_true.iloc[0])
                    a = raw[f"{int(cell)}|{est}|tau"].astype(float) - tau
                    b = raw[f"{int(cell)}|{ref}|tau"].astype(float) - tau
                    m = np.isfinite(a) & np.isfinite(b)
                    a, b = a[m], b[m]
                    idx = rng.integers(0, len(a), (B, len(a)))
                    bs = 0.5 * (np.log((a[idx] ** 2).mean(1)) - np.log((b[idx] ** 2).mean(1)))
                    lr = 0.5 * np.log((a ** 2).mean() / (b ** 2).mean())
                    rows.append(dict(graph=gk, mech=mech, n=int(n), estimator=est, ref=ref, R=int(m.sum()), rmse=float(np.sqrt((a ** 2).mean())), rmse_ref=float(np.sqrt((b ** 2).mean())),
                                     bias=float(a.mean()), bias_ref=float(b.mean()), sd=float(a.std(ddof=1)), sd_ref=float(b.std(ddof=1)),
                                     log_ratio=float(lr), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975))))
                    ln.append((np.log(n), lr)); boots.append(bs)
                if len(ln) >= 2:
                    x = np.array([t[0] for t in ln]); y = np.array([t[1] for t in ln]); Bs = np.array(boots)
                    xc = x - x.mean()
                    bsl = (Bs * xc[:, None]).sum(0) / (xc ** 2).sum()
                    sl.append(dict(graph=gk, mech=mech, estimator=est, ref=ref, n_points=len(ln), slope=float((y * xc).sum() / (xc ** 2).sum()),
                                   slope_lo=float(np.quantile(bsl, .025)), slope_hi=float(np.quantile(bsl, .975)), first=float(y[0]), last=float(y[-1])))
T = pd.DataFrame(rows)
T.to_csv(os.path.join(RES, "summary", "e14_learners_by_n.csv"), index=False)
SL = pd.DataFrame(sl)
SL["direction_in_graph"] = np.where(SL.slope_hi < 0, "falls", np.where(SL.slope_lo > 0, "rises", "undecided"))
V = SL.pivot_table(index=["mech", "estimator", "ref"], columns="graph", values="direction_in_graph", aggfunc="first").reset_index()
V["verdict"] = [("falls with n" if (r.er == "falls" and r.sbm == "falls") else "rises with n" if (r.er == "rises" and r.sbm == "rises") else "undecided at this R") for r in V.itertuples()] if {"er", "sbm"} <= set(V.columns) else "n/a"
SL.to_csv(os.path.join(RES, "summary", "e14_learner_slopes.csv"), index=False)
V.to_csv(os.path.join(RES, "summary", "e14_learner_verdicts.csv"), index=False)
print("E14 cells:", d.cell.nunique(), "of 18")
print(T[T.ref == "OLS_lin_f"].pivot_table(index=["graph", "mech", "estimator"], columns="n", values="log_ratio").round(2).to_string())
print(SL.round(2).to_string())
print(V.to_string())

# ---------------- E15
e = load("e15")
if len(e):
    e = map_class(e)
    e["mech"] = mech_label(e)
    e["gk"] = e.graph_kind
    e["n_"] = e.graph_n.astype(int)
    e["dd"] = e.graph_d.astype(int)
    NG, MATERIAL = 32000, 0.05

    def two_term(n, rmse):
        w = 1 / rmse ** 2
        A = np.column_stack([np.ones(len(n)), 1 / n]) * w[:, None]
        (b2, v), _ = nnls(A, rmse ** 2 * w)
        return np.sqrt(b2), v, float(np.max(np.abs(np.sqrt(b2 + v / n) / rmse - 1)))

    full = e.groupby(["dd", "gk", "mech", "mech_gamma", "estimator"]).n_.nunique()
    keep = full[full == 4].index
    fits = {}
    for key in keep:
        s = e[(e.dd == key[0]) & (e.gk == key[1]) & (e.mech == key[2]) & (e.mech_gamma == key[3]) & (e.estimator == key[4])].sort_values("n_")
        fits[key] = two_term(s.n_.values.astype(float), s.rmse.values) + (float(s.bias_se.iloc[-1]),)
    cross = []
    for (dd, gk, m, g), s0 in e.groupby(["dd", "gk", "mech", "mech_gamma"]):
        if (dd, gk, m, g, "OLS_lin_f") not in fits:
            continue
        bl, vl, el_, sl_ = fits[(dd, gk, m, g, "OLS_lin_f")]
        base = s0[s0.estimator == "OLS_lin_f"].set_index("n_")
        for est in ("OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle"):
            if (dd, gk, m, g, est) not in fits:
                continue
            br, vr, er_, sr_ = fits[(dd, gk, m, g, est)]
            s = s0[s0.estimator == est].set_index("n_").sort_index()
            lr = np.log(s.rmse / base.rmse.reindex(s.index))
            below = lr.index[lr < 0].tolist()
            z = (bl - br) / (sr_ + sl_)
            smaller = (bl - br) > MATERIAL and z > 2
            if below:
                status, nobs = "observed", float(min(below))
            elif not smaller and vr >= vl:
                status, nobs = "never", np.nan
            elif smaller and vr > vl:
                status, nobs = ("predicted_on_grid_range" if (vr - vl) / (bl ** 2 - br ** 2) <= NG else "predicted_beyond_grid"), np.nan
            elif smaller:
                status, nobs = "below_at_all_n", 0.0
            else:
                status, nobs = "reversal_above_n", np.nan
            nstar = (vr - vl) / (bl ** 2 - br ** 2) if (smaller and vr > vl) else np.nan
            cross.append(dict(d=dd, graph=gk, mech=m, gamma=g, estimator=est, status=status, n_cross_observed=nobs, n_star_model=nstar, floor_richer=br, floor_lin_f=bl,
                              floor_diff_z=z, fit_err_richer=er_, fit_err_lin_f=el_, poor_fit=bool(max(er_, el_) > 0.15),
                              abs_bias_richer_n32000=float(abs(s.bias.iloc[-1])), abs_bias_lin_f_n32000=float(abs(base.bias.iloc[-1])), **{f"logratio_n{int(n)}": v for n, v in lr.items()}))
    C = pd.DataFrame(cross)
    C.to_csv(os.path.join(RES, "summary", "e15_crossover.csv"), index=False)
    print("E15 complete cells:", len(C))
    out = {}
    for (dd, est, m), s in C.groupby(["d", "estimator", "mech"]):
        o = s.n_cross_observed.dropna()
        print(f"d={dd} {est:10s} {m:18s} cells={len(s)} observed={int((s.status=='observed').sum())} never={int((s.status=='never').sum())} "
              f"pred={int(s.status.str.startswith('predicted').sum())} obs_n={o.min() if len(o) else '-'}..{o.max() if len(o) else '-'} floor_r={s.floor_richer.median():.2f} floor_lin={s.floor_lin_f.median():.2f}")
    # also the flat-bias check: OLS_lin_f floor by degree
    ex = []
    for (dd, gk, m, g), s in e[e.estimator == "OLS_lin_f"].groupby(["dd", "gk", "mech", "mech_gamma"]):
        s = s.sort_values("n_")
        if len(s) == 4:
            ex.append(dict(d=dd, graph=gk, mech=m, gamma=g, slope_absbias=np.polyfit(np.log(s.n_), np.log(np.abs(s.bias) + 1e-9), 1)[0], slope_sd=np.polyfit(np.log(s.n_), np.log(s.sd), 1)[0],
                           bias_n32000=float(s.bias.iloc[-1]), sd_n32000=float(s.sd.iloc[-1])))
    X = pd.DataFrame(ex)
    X.to_csv(os.path.join(RES, "summary", "e15_linf_scaling.csv"), index=False)
    print(X.groupby(["d", "mech"])[["slope_absbias", "slope_sd", "bias_n32000"]].median().round(2).to_string())
