"""Cell-level tables behind each figure / table of the paper.  One function per table; each writes results/tables/<name>.csv
(one row per cell x estimator [x graph draw where stated], with mean, Monte Carlo SE and replicate counts).
Usage: python -m netgate.tables <name> [<name> ...]   (or `all`).  Table -> script map: see code/README.md."""
from __future__ import annotations
import os, sys, ast
import numpy as np
import pandas as pd
from . import analysis as A

OUT = os.path.join(A.ROOT, "tables")
S_NORM = 2.0   # |direct| + |indirect| in the synthetic outcomes


def _cfg_cols(cfg):
    c = cfg.copy()
    c["design_p"] = c["design"].map(lambda s: (lambda d: d.get("p", (d["a"] + d["b"]) / 2 if "a" in d else np.nan))(ast.literal_eval(s))
                                    if isinstance(s, str) else np.nan)
    c["design_type"] = c["design"].map(lambda s: ast.literal_eval(s).get("type") if isinstance(s, str) else None)
    c["kind"] = c["resp"].map(lambda s: ast.literal_eval(s).get("kind") if isinstance(s, str) else None)
    c["par"] = c["resp"].map(lambda s: ast.literal_eval(s).get("par") if isinstance(s, str) else np.nan)
    return c[["cell", "suite", "graph", "rname", "sig", "design_type", "design_p", "kind", "par", "R", "ngraphs"]]


def _theory_per_graph(th):
    ex = th[th["feature"].str.startswith("exact:")].copy()
    ex["est"] = ex["feature"].str.split(":").str[1]
    mc = th[th["feature"].str.startswith("mc:")].copy()
    mc["est"] = mc["feature"].str.split(":").str[1]
    keep = ["cell", "gi", "est", "L", "Z1", "Z0", "bias", "V_sand", "V_iid", "V_noise", "resid_var"]
    mc = mc[keep].rename(columns={"L": "L_th", "Z1": "Z1_th", "Z0": "Z0_th", "bias": "bias_th_mc"})
    if "bias_exact" not in ex:                       # suites without an exact projection (e.g. learners)
        ex["bias_exact"] = np.nan
    ex = ex[["cell", "gi", "est", "bias_exact"]]
    return mc.merge(ex, on=["cell", "gi", "est"], how="left")


def spine(suite):
    """H1/H2: measured bias, SD, RMSE vs the design-level prediction (exact or MC projection bias, sandwich SD), per cell
    and estimator, averaged over graph draws; ratios computed per graph draw first."""
    reps, gr, th, cfg = A.load(suite)
    m = A.est_metrics(reps, S_NORM)
    m = m[m["est"].isin(["DM", "L", "Q", "G", "O"])]
    tp = _theory_per_graph(th)
    d = m.merge(tp, on=["cell", "gi", "est"], how="left")
    d["bias_pred"] = d["bias_exact"].fillna(d["bias_th_mc"])
    d["sd_pred"] = np.sqrt(d["V_sand"])
    d["sd_pred_iid"] = np.sqrt(d["V_iid"])
    d["sd_ratio"] = np.where(d["sd_pred"] > 1e-6, d["sd"] / d["sd_pred"], np.nan)  # undefined when the predicted SD is ~0 (noise-free linear response)
    d["bias_over_sd"] = d["bias"].abs() / d["sd"]
    g = d.groupby(["cell", "est"]).agg(
        R=("R", "sum"), ng=("gi", "nunique"), tau=("tau", "mean"), bias=("bias", "mean"), bias_se=("bias_se", lambda x: np.sqrt((x ** 2).mean() / len(x))),
        bias_gsd=("bias", "std"), bias_pred=("bias_pred", "mean"), sd=("sd", "mean"), sd_pred=("sd_pred", "mean"),
        sd_pred_iid=("sd_pred_iid", "mean"), sd_ratio=("sd_ratio", "mean"), sd_ratio_gsd=("sd_ratio", "std"),
        rmse=("rmse", "mean"), rmse_se=("rmse_se", "mean"), nrmse=("nrmse", "mean"), bias_over_sd=("bias_over_sd", "mean"),
        sign_err=("sign_err", "mean"), L_meas=("lev_med", "mean"), L_th=("L_th", "mean"), Z1_th=("Z1_th", "mean")).reset_index()
    g = g.merge(_cfg_cols(cfg), on="cell", how="left")
    return g


def paired(suite, ref="L", n_boot=400, seed=0):
    """H3: RMSE of each estimator relative to `ref` on the *same* assignment draws (ratio of mean squared errors, square-rooted),
    with a percentile bootstrap CI over draws (graph draws pooled); draws where either estimator is undefined are dropped and the
    share of draws kept is reported.  ratio < 1: the estimator beats `ref` in RMSE."""
    reps, gr, th, cfg = A.load(suite)
    rng = np.random.default_rng(seed)
    rows = []
    for cell, g in reps.groupby("cell"):
        tau = g["tau"].to_numpy(float)
        er = g[ref].to_numpy(float) - tau
        for e in A.EST_COLS:
            if e == ref or e not in g:
                continue
            ee = g[e].to_numpy(float) - tau
            ok = np.isfinite(er) & np.isfinite(ee)
            kept = ok.mean()
            if ok.sum() < 20:
                rows.append(dict(cell=cell, est=e, ref=ref, kept=kept)); continue
            a, b = ee[ok] ** 2, er[ok] ** 2
            idx = rng.integers(0, ok.sum(), (n_boot, ok.sum()))
            rb = np.sqrt(a[idx].mean(1) / b[idx].mean(1))
            rows.append(dict(cell=cell, est=e, ref=ref, kept=kept, rmse=np.sqrt(a.mean()), rmse_ref=np.sqrt(b.mean()),
                             ratio=np.sqrt(a.mean() / b.mean()), ratio_lo=np.quantile(rb, .025), ratio_hi=np.quantile(rb, .975),
                             bias=(ee[ok]).mean(), sd=ee[ok].std(ddof=1)))
    out = pd.DataFrame(rows).merge(_cfg_cols(cfg), on="cell", how="left")
    return out


IN_MODEL = ["lin", "conc", "conv", "conv6", "pow2"]       # responses the REG-L/Q family can represent (to curvature)
SCORES = ["ev", "ev_lin", "ev_q5", "spread", "bound_c", "sqrtL"]


def _true_bias(th, cfg, feat="L"):
    """Design-level (exact where the exact projection applies, else Monte Carlo projection) bias of REG-`feat` per cell x graph."""
    tp = _theory_per_graph(th)
    tp = tp[tp["est"] == feat].merge(cfg[["cell", "resp"]], on="cell")
    w2 = tp["resp"].map(lambda s: ast.literal_eval(s).get("w2", 0.0))
    ok_exact = tp["bias_exact"].notna() & (w2 == 0)        # exact projection assumes the 1-hop response
    tp["bias_true"] = np.where(ok_exact, tp["bias_exact"], tp["bias_th_mc"])
    return tp[["cell", "gi", "bias_true"]]


def _auc(score, y):
    """Mann-Whitney AUC of `score` for the binary event `y` (ties count 1/2); nan if one class is empty."""
    from scipy.stats import rankdata
    y = np.asarray(y, bool)
    n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(score)
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def diag_units(suite="diag"):
    """H6 unit table: one row per cell x graph draw: median data-only score over assignment draws, SD(y), the true projection bias
    and the realised mean error, plus the within-cell Spearman of score with the realised |error| over draws."""
    from scipy.stats import spearmanr
    reps, gr, th, cfg = A.load(suite)
    reps = reps.assign(sqrtL=np.sqrt(reps["lev_L"]), err=(reps["L"] - reps["tau"]).abs())
    tb = _true_bias(th, cfg)
    rows = []
    for (cell, gi), g in reps.groupby(["cell", "gi"]):
        r = dict(cell=cell, gi=gi, sdy=g["sdy"].mean(), err_mean=(g["L"] - g["tau"]).mean(), err_rmse=np.sqrt(((g["L"] - g["tau"]) ** 2).mean()),
                 n_draws=len(g))
        for sc in SCORES:
            v = g[sc].to_numpy(float); ok = np.isfinite(v)
            r[sc] = np.median(v[ok]) if ok.sum() > 5 else np.nan
            r["rho_" + sc] = spearmanr(v[ok], g["err"].to_numpy()[ok])[0] if ok.sum() > 10 else np.nan
        rows.append(r)
    u = pd.DataFrame(rows).merge(tb, on=["cell", "gi"], how="left").merge(_cfg_cols(cfg), on="cell", how="left")
    rk = cfg.set_index("cell")["resp"].map(ast.literal_eval)
    u["mech"] = u["cell"].map(lambda c: "w2" if rk[c].get("w2", 0) > 0 else (rk[c]["kind"] if rk[c]["kind"] in ("thresh", "cnt", "cntsat", "inter", "peer") else u.loc[u["cell"] == c, "rname"].iloc[0]))
    u["in_model"] = u["mech"].isin(IN_MODEL)
    u["abs_bias"] = u["bias_true"].abs()
    return u


def diag_eval(suite="diag", thr_grid=(0.05, 0.1, 0.2)):
    """H6 headline: for each score, population (in-model responses / failure cases / all) and graph family, the Spearman correlation
    of the cell-level score with |true bias|, the AUC for the event |bias| > t SD(y), and precision/recall of the flag score > t SD(y);
    t in thr_grid used for both the event and the flag (the primary pair is 0.1/0.1)."""
    from scipy.stats import spearmanr
    u = diag_units(suite)
    u["fam"] = u["graph"].str.split(":").str[0]
    rows = []
    for pop, m in (("in_model", u["in_model"]), ("failure", ~u["in_model"]), ("all", u["in_model"] | True)):
        for fam in ["all"] + sorted(u["fam"].unique()):
            d = u[m & ((u["fam"] == fam) | (fam == "all"))]
            d = d[d["abs_bias"].notna()]
            if len(d) < 10:
                continue
            for sc in SCORES:
                for t in thr_grid:
                    ev_ = (d["abs_bias"] > t * d["sdy"]).to_numpy()
                    ok = d[sc].notna().to_numpy()
                    s = d[sc].to_numpy(float)
                    flag = s > t * d["sdy"].to_numpy()
                    tp_ = (flag & ev_ & ok).sum()
                    rows.append(dict(pop=pop, fam=fam, score=sc, t=t, n=int(ok.sum()), prevalence=ev_[ok].mean(),
                                     spearman=spearmanr(s[ok], d["abs_bias"].to_numpy()[ok])[0],
                                     auc=_auc(s[ok], ev_[ok]), flag_rate=flag[ok].mean(),
                                     precision=tp_ / max(1, (flag & ok).sum()), recall=tp_ / max(1, (ev_ & ok).sum()),
                                     rho_within_med=d["rho_" + sc].median()))
    return pd.DataFrame(rows)


def diag_posthoc(suite="diag"):
    """H6 post hoc (deviation 9): the EV pieces as a *signed* bias estimate b = -e1*s1 + e0*s0 with its noise se_b (from the stored
    corner standard errors), per cell x graph draw (medians over assignment draws), versus the true projection bias and the sampling
    SD of REG-L itself. Rows: population (in_model / failure / all); columns: Spearman of b with the signed bias and of |b| with |bias|,
    OLS slope of bias on b (1 = calibrated), the median noise se_b relative to SD(REG-L) and to |bias|, and the share of cells where
    the bias exceeds se_b (the cells where any extrapolation test can see it)."""
    from scipy.stats import spearmanr
    reps, gr, th, cfg = A.load(suite)
    reps = reps.assign(b_sgn=-reps["ev_e1"] * reps["ev_s1"] + reps["ev_e0"] * reps["ev_s0"],
                       b_se=np.hypot(reps["ev_se1"] * reps["ev_s1"], reps["ev_se0"] * reps["ev_s0"]))
    g = reps.groupby(["cell", "gi"]).agg(b=("b_sgn", "median"), se_b=("b_se", "median"), sd_tau=("L", "std"), sdy=("sdy", "mean")).reset_index()
    u = diag_units(suite)[["cell", "gi", "bias_true", "abs_bias", "in_model", "mech"]].merge(g, on=["cell", "gi"])
    rows = []
    for pop, m in (("in_model", u["in_model"]), ("failure", ~u["in_model"]), ("all", u["in_model"] | True)):
        d = u[m & u["bias_true"].notna()]
        sl = np.polyfit(d["b"], d["bias_true"], 1)[0]
        rows.append(dict(pop=pop, n=len(d), sp_signed=spearmanr(d["b"], d["bias_true"])[0],
                         sp_abs=spearmanr(d["b"].abs(), d["abs_bias"])[0], slope_bias_on_b=sl,
                         med_se_over_sd_tau=(d["se_b"] / d["sd_tau"]).median(), med_se_over_absbias=(d["se_b"] / d["abs_bias"].clip(lower=1e-3)).median(),
                         share_bias_gt_se=(d["abs_bias"] > d["se_b"]).mean(), share_bias_gt_sdtau=(d["abs_bias"] > d["sd_tau"]).mean(),
                         share_bias_gt_se_among_gt_sdtau=(d["abs_bias"] > d["se_b"])[d["abs_bias"] > d["sd_tau"]].mean()))
    return pd.DataFrame(rows)


def diag_failures(suite="diag", sc="ev", t=0.1):
    """Cells where the primary flag disagrees with the event (missed biases and false alarms) with their scores."""
    u = diag_units(suite)
    ev_ = u["abs_bias"] > t * u["sdy"]
    flag = u[sc] > t * u["sdy"]
    u["outcome"] = np.select([ev_ & ~flag, ~ev_ & flag, ev_ & flag], ["missed", "false_alarm", "hit"], "correct_reject")
    return u[u["outcome"].isin(["missed", "false_alarm"])].sort_values("outcome")


def collapse_cells(suite="collapse"):
    """H1': per cell x graph draw (REG-L): measured variance and bias, the design-level predictors (leverage-based variance from the
    graph's own degree distribution, sandwich variance, closed forms from mean / harmonic-mean degree) and the corner distance Z."""
    reps, gr, th, cfg = A.load(suite)
    m = A.est_metrics(reps, S_NORM)
    m = m[m["est"] == "L"][["cell", "gi", "R", "tau", "bias", "bias_se", "sd", "rmse", "lev_med"]]
    tp = _theory_per_graph(th)
    tp = tp[tp["est"] == "L"].drop(columns="est")
    d = m.merge(tp, on=["cell", "gi"]).merge(gr[["cell", "gi", "n", "dmean", "dharm", "dmax"]], on=["cell", "gi"]).merge(
        _cfg_cols(cfg), on="cell")
    p = d["design_p"].astype(float)
    d["fam"] = d["graph"].str.split(":").str[0]
    d["real"] = d["fam"].isin(["stanford3", "ego"])
    d["var_meas"] = d["sd"] ** 2
    d["Z1_sq"] = d["Z1_th"] ** 2
    d["L_closed_mean"] = (1 + d["dmean"]) / (p * (1 - p))
    d["L_closed_harm"] = (1 + d["dharm"]) / (p * (1 - p))
    d["Z1_sq_closed_mean"] = (1 - p) * (1 + d["dmean"]) / p
    d["var_lev_th"] = d["resid_var"] * d["L_th"] / d["n"]
    d["var_lev_mean"] = d["resid_var"] * d["L_closed_mean"] / d["n"]
    d["var_lev_harm"] = d["resid_var"] * d["L_closed_harm"] / d["n"]
    d["bias_pred"] = d["bias_th_mc"]
    return d


def collapse_summary(suite="collapse"):
    """H1': variance predictors compared with the measured variance per graph family (log-ratio mean, SD, share inside [0.7,1.4] of the
    SD ratio) and pooled log-log fits of the measured variance / |bias| on the corner distance; fitted on the synthetic families only,
    real graphs (Stanford3, ego-Facebook) held out."""
    d = collapse_cells(suite)
    d = d[(d["var_meas"] > 0) & (d["sig"].astype(float) > 0)]       # sigma = 0 slice has a (design-only) variance too; kept in collapse_cells
    rows = []
    for fam, g in list(d.groupby("fam")) + [("ALL_synthetic", d[~d["real"]]), ("ALL_real", d[d["real"]])]:
        for nm in ["var_lev_th", "V_sand", "V_iid", "var_lev_mean", "var_lev_harm"]:
            r = np.sqrt(g["var_meas"] / g[nm])               # SD ratio
            rows.append(dict(group=fam, predictor=nm, n_cells=len(g), sd_ratio_mean=r.mean(), sd_ratio_sd=r.std(),
                             log_sd_ratio_rmse=np.sqrt((np.log(r) ** 2).mean()), share_in_band=((r > 0.7) & (r < 1.4)).mean()))
    for fam, g in list(d.groupby("fam")) + [("ALL_synthetic", d[~d["real"]]), ("ALL_real", d[d["real"]])]:
        e = g["bias"] - g["bias_pred"]                       # measured minus design-level projection bias (error units)
        rows.append(dict(group=fam, predictor="bias_projection", n_cells=len(g), bias_err_mean=e.mean(), bias_err_rmse=np.sqrt((e ** 2).mean()),
                         bias_err_rmse_over_S=np.sqrt((e ** 2).mean()) / S_NORM, abs_bias_mean=g["bias"].abs().mean(),
                         share_within_2se=(e.abs() < 2 * g["bias_se"]).mean()))
    out = pd.DataFrame(rows)
    # pooled collapse fit: log var_meas*n/resid_var = a + b log L (b = 1 means variance scales with the leverage alone)
    fits = []
    syn, real = d[~d["real"]], d[d["real"]]
    for xname in ["L_th", "L_closed_mean", "L_closed_harm"]:
        y = np.log(syn["var_meas"] * syn["n"] / syn["resid_var"]); x = np.log(syn[xname])
        b, a = np.polyfit(x, y, 1)
        pred = lambda dd: a + b * np.log(dd[xname])
        for nm, dd in (("synthetic", syn), ("real_heldout", real)):
            res = np.log(dd["var_meas"] * dd["n"] / dd["resid_var"]) - pred(dd)
            fits.append(dict(group=nm, predictor="fit:" + xname, n_cells=len(dd), slope=b, intercept=a,
                             log_var_rmse=np.sqrt((res ** 2).mean()), log_var_bias=res.mean(),
                             r2=1 - (res ** 2).sum() / ((np.log(dd["var_meas"] * dd["n"] / dd["resid_var"]) - np.log(dd["var_meas"] * dd["n"] / dd["resid_var"]).mean()) ** 2).sum()))
    return pd.concat([out, pd.DataFrame(fits)], ignore_index=True)


def declared_M(kind, par, lo=0.1, hi=0.9):
    """Declared curvature bound sup |h''(g)| of the normalised response over the interior exposure range [lo, hi] (oracle value, used
    only for the 'declared-M' bias-aware interval; the estimated-M interval uses the data-only Mhat)."""
    g = np.linspace(lo, hi, 401)
    if kind == "exp":
        if abs(par) < 1e-8:
            return 0.0
        return float(np.max(np.abs(par ** 2 * np.exp(par * g) / np.expm1(par))))
    if kind == "pow":
        return float(np.max(np.abs(par * (par - 1) * g ** (par - 2))))
    return np.nan


def coverage(suite="cover", only=None):
    """H7: coverage and mean width of 95% intervals for REG-L (iid OLS, HC sandwich, block-bootstrap percentile and normal) and REG-O
    (iid, HC), plus bias-aware intervals tau_hat +/- (1.96 se_boot + b) with b = M (g^2 + (1-g)^2)/2 (g = p) for the declared M and for the
    data-only estimate Mhat.  'centred' coverage measures the variance part only (interval centred at the mean of tau_hat over draws).
    One row per cell x interval; draws pooled over graph draws; binomial MC SE."""
    reps, gr, th, cfg = A.load(suite)
    if only:                                   # suites that mix interval cells with other cells (h9x)
        reps = reps[reps["cell"].str.startswith(only)]; cfg = cfg[cfg["cell"].str.startswith(only)]
        gr = gr[gr["cell"].str.startswith(only)]; th = th[th["cell"].str.startswith(only)]
    c = _cfg_cols(cfg).set_index("cell")
    rows = []
    for cell, g in reps.groupby("cell"):
        k = c.loc[cell]
        tau = g["tau"].to_numpy(float)
        p = float(k["design_p"])
        Md = declared_M(k["kind"], float(k["par"]))
        gb = p ** 2 + (1 - p) ** 2
        bd = Md * gb / 2
        mean_hat = g.groupby("gi")["L"].transform("mean").to_numpy(float)
        spec = {}
        L = g["L"].to_numpy(float)
        for nm, se in (("L_iid", g["se_iid_L"]), ("L_hc", g["se_hc_L"]), ("L_boot_norm", g["se_boot_L"])):
            h = 1.96 * se.to_numpy(float)
            spec[nm] = (np.abs(L - tau) <= h, 2 * h, np.abs(L - mean_hat) <= h)
        spec["L_boot_pct"] = ((g["bq_lo_L"] <= tau) & (tau <= g["bq_hi_L"])).to_numpy(), (g["bq_hi_L"] - g["bq_lo_L"]).to_numpy(float), None
        hb = 1.96 * g["se_boot_L"].to_numpy(float)
        spec["L_bias_aware_declared"] = (np.abs(L - tau) <= hb + bd, 2 * (hb + bd), None)
        be = g["bound_c"].to_numpy(float)
        spec["L_bias_aware_est"] = (np.abs(L - tau) <= hb + be, 2 * (hb + be), None)
        if "O" in g:
            O = g["O"].to_numpy(float)
            for nm, se in (("O_iid", g["se_iid_O"]), ("O_hc", g["se_hc_O"])):
                h = 1.96 * se.to_numpy(float)
                spec[nm] = (np.abs(O - tau) <= h, 2 * h, np.abs(O - g.groupby("gi")["O"].transform("mean").to_numpy(float)) <= h)
        for nm, (cov, w, cen) in spec.items():
            ok = np.isfinite(w) & np.isfinite(cov.astype(float))
            cv = cov[ok].mean()
            rows.append(dict(cell=cell, interval=nm, n=int(ok.sum()), coverage=cv, cov_se=np.sqrt(cv * (1 - cv) / ok.sum()),
                             width=np.nanmean(w[ok]), coverage_centred=(cen[ok].mean() if cen is not None else np.nan),
                             M_declared=Md, bias_term_declared=bd, bias_term_est=np.nanmean(be)))
    out = pd.DataFrame(rows).merge(_cfg_cols(cfg), on="cell", how="left")
    # design-level bias (exact / MC projection) for context
    tp = _theory_per_graph(th)
    tp = tp[tp["est"] == "L"].groupby("cell").agg(bias_pred=("bias_exact", "mean"), bias_mc=("bias_th_mc", "mean"), L_th=("L_th", "mean")).reset_index()
    tp["bias_pred"] = tp["bias_pred"].fillna(tp["bias_mc"])
    return out.merge(tp[["cell", "bias_pred", "L_th"]], on="cell", how="left")


def _cfg_full(cfg):
    """Config columns of any suite: response parameters, design (type, p, resolution), mis-observation, panel, graph family and size."""
    c = cfg.copy()
    rk = c["resp"].map(ast.literal_eval)
    dk = c["design"].map(ast.literal_eval)
    out = pd.DataFrame(dict(cell=c["cell"], suite=c["suite"], graph=c["graph"], rname=c["rname"], sig=c["sig"].astype(float),
                            kind=rk.map(lambda r: r.get("kind")), par=rk.map(lambda r: r.get("par", np.nan)),
                            w2=rk.map(lambda r: r.get("w2", 0.0)), rho=rk.map(lambda r: r.get("rho", np.nan)),
                            hdir=rk.map(lambda r: r.get("hdir", False)), hdeg=rk.map(lambda r: r.get("hdeg", False)),
                            beta=rk.map(lambda r: r.get("beta", 1.0)), gamma=rk.map(lambda r: r.get("gamma", 1.0)),
                            design_type=dk.map(lambda d: d.get("type")), design_p=dk.map(lambda d: d.get("p", np.nan)),
                            gcr_res=dk.map(lambda d: d.get("res", np.nan)),
                            des_a=dk.map(lambda d: d.get("a", np.nan)), des_b=dk.map(lambda d: d.get("b", np.nan)),
                            tier=c["tier"] if "tier" in c else None,
                            obs_rewire=c["obs_rewire"].astype(float) if "obs_rewire" in c else 0.0,
                            panel=c["panel"] if "panel" in c else None, R=c["R"].astype(int), ngraphs=c["ngraphs"].astype(int)))
    out["fam"] = out["graph"].str.split(":").str[0]
    out["n_nominal"] = out["graph"].str.extract(r"n=(\d+)")[0].astype(float)
    return out


def cells(suite):
    """Generic cell x estimator table for any suite (bias, MC SE, SD, RMSE, RMSE/S, sign error, undefined share, leverage), averaged over
    graph draws with the across-graph SD of bias and RMSE, joined with the full configuration, the design-level projection bias of REG-L
    (exact or Monte Carlo) where the theory was computed, and graph statistics (mean degree, edge-cut fraction of the cluster design)."""
    reps, gr, th, cfg = A.load(suite)
    ct = A.cell_table(reps, gr, th, cfg, S_NORM)
    out = ct.merge(_cfg_full(cfg), on="cell", how="left")
    gs = gr.groupby("cell").agg(n=("n", "mean"), dmean=("dmean", "mean"), dmax=("dmax", "mean"), cut=("cut", "mean"), K=("K", "mean")).reset_index()
    out = out.merge(gs, on="cell", how="left")
    if len(th):
        tp = _theory_per_graph(th)
        for f in ("L", "Q"):
            t = tp[tp["est"] == f].copy()
            w = t["cell"].map(out.drop_duplicates("cell").set_index("cell")["w2"])
            t["bias_pred"] = np.where(t["bias_exact"].notna() & (w == 0), t["bias_exact"], t["bias_th_mc"])
            t = t.groupby("cell").agg(bias_pred=("bias_pred", "mean"), L_th=("L_th", "mean"), V_sand=("V_sand", "mean")).reset_index()
            t["est"] = f
            out = out.merge(t, on=["cell", "est"], how="left", suffixes=("", "_dup")) if f == "L" else out.merge(
                t[["cell", "est", "bias_pred"]].rename(columns={"bias_pred": "bias_pred_Q"}), on=["cell", "est"], how="left")
    return out


def tangent_summary():
    """H9: one row per (graph, response, noise, panel design kind, T, estimator). Estimators: pooled REG-L / REG-Q / oracle (suite tangent,
    pre-declared) and the per-period tangent averages TAN / TANs (suite tangent2, post hoc, deviation 10; its pooled L reproduces
    suite tangent).  Reference rows within the same (graph, response, noise, T): `one` = a single Bernoulli(.5) period (usual experiment,
    1 measurement) and `rep` = T-1 repeated Bernoulli(.5) periods (matched measurements, no p variation); `ratio_rep` is RMSE over the
    RMSE of pooled REG-L under `rep`, `ratio_one` over pooled REG-L under `one`.  Bias is the signed bias (tau = 2)."""
    a = cells("tangent")
    try:
        b = cells("tangent2")
        b = b[b["est"].isin(["TAN", "TANs"])]
        a = pd.concat([a, b], ignore_index=True)
    except Exception:
        pass
    pk = a["panel"].map(ast.literal_eval)
    a["design"] = pk.map(lambda d: d["kind"])
    a["T"] = pk.map(lambda d: d["T"])
    a["d"] = a["dmean"].round().astype(int)
    key = ["graph", "rname", "sig"]
    ref = a[(a["est"] == "L")]
    one = ref[ref["design"] == "bern_one"].set_index(key)["rmse"].rename("rmse_one")
    # `one` and `het` exist only for T = 6; `rep` for both T (its measurements = T-1)
    rep = ref[ref["design"] == "bern_rep"].set_index(key + ["T"])["rmse"].rename("rmse_rep")
    a = a.join(one, on=key).join(rep, on=key + ["T"])
    a["ratio_one"] = a["rmse"] / a["rmse_one"]
    a["ratio_rep"] = a["rmse"] / a["rmse_rep"]
    a["measurements"] = np.where(a["design"].isin(["bern_one", "bern_het"]), 1, a["T"] - 1)
    return a[["graph", "d", "rname", "sig", "design", "T", "measurements", "est", "bias", "bias_se", "sd", "rmse", "nrmse", "bias_gsd",
              "ratio_one", "ratio_rep", "ng", "R_x"]].sort_values(["d", "rname", "sig", "T", "design", "est"])


def gcr_summary():
    """H5 (GCR): one row per (graph, response, cluster resolution, estimator). `res` = 0 is the Bernoulli(.5) reference. `rmse_ratio` is
    the RMSE over that of REG-L under Bernoulli(.5) on the same graph and response (paired reference; different assignments, same graph draws),
    `bias_ratio` likewise for |bias| of REG-L. `cut` = share of edges between clusters (1 = Bernoulli), `K` = number of clusters (mean over
    draws); for graphs with 3 draws the bias/SD columns are means over the draws and `bias_gsd` is their SD across draws."""
    a = cells("gcr")
    try:
        a = pd.concat([a, cells("gcr2")], ignore_index=True)       # post hoc, deviation 11
    except Exception:
        pass
    a["res"] = a["gcr_res"].fillna(0.0)
    key = ["graph", "rname"]
    ref = a[(a["est"] == "L") & (a["res"] == 0)].set_index(key)[["rmse", "bias", "sd"]].add_suffix("_bern")
    a = a.join(ref, on=key)
    a["rmse_ratio"] = a["rmse"] / a["rmse_bern"]
    a["bias_ratio"] = a["bias"].abs() / a["bias_bern"].abs()
    a["sd_ratio"] = a["sd"] / a["sd_bern"]
    return a[["graph", "rname", "res", "est", "bias", "bias_se", "bias_gsd", "sd", "rmse", "nrmse", "lev", "cut", "K", "rmse_ratio", "bias_ratio",
              "sd_ratio", "ng", "R_x"]].sort_values(["graph", "rname", "res", "est"])


def stress_summary():
    """H4 (misspecification stress): one row per (block, scenario, estimator). `block` = mech (response mechanism outside the exposure model,
    sigma in {.5, 1} pooled) or map (omitted interference range `w2` x share `q` of edges rewired in the observed graph; concave and convex
    responses stay separate). Columns: mean over the 4 graphs and sigma of the bias, SD and normalised RMSE (RMSE / 2), the worst graph's
    nrmse (`nrmse_max`, graph in `worst`) and the best (`nrmse_min`)."""
    a = cells("stress")
    p = a["cell"].str.split(".", expand=True)
    a["block"], a["gname"] = p[1], p[2]
    a["scen"] = np.where(a["block"] == "mech", p[3], p[3] + ".w" + a["w2"].astype(str) + ".q" + a["obs_rewire"].astype(str))
    rows = []
    for (b, sc, e), g in a.groupby(["block", "scen", "est"]):
        gg = g.groupby("gname")["nrmse"].mean()
        rows.append(dict(block=b, scen=sc, est=e, w2=g["w2"].iloc[0] if b == "map" else np.nan, q=g["obs_rewire"].iloc[0] if b == "map" else np.nan, bias=g["bias"].mean(), sd=g["sd"].mean(), nrmse=g["nrmse"].mean(), nrmse_min=gg.min(),
                         nrmse_max=gg.max(), worst=gg.idxmax(), undefined=g["undefined"].mean(), n_cells=len(g)))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- H3' (Brief rev. 5): exposed-unit-count rule, held-out test
KMAP = {0.0: "HJ0", 0.10: "HJx10", 0.25: "HJx25", 0.40: "HJx40"}          # relaxed Hajek, exact binomial exposure probabilities
NE_MIN_RULE = 25.0                                                          # declared kappa' rule: smallest kappa' with min-arm N_e >= 25


def _insample_stats(cfg):
    """Prediction ingredients (htpred.stats) for cells of earlier suites that did not store them: regenerate the graph and outcome model
    from the cell's configuration (graph seed = 1000 * suite seed (0) + gi)."""
    from . import graphs, outcomes, htpred
    rows = []
    for _, r in cfg.iterrows():
        resp = ast.literal_eval(r["resp"]); des = ast.literal_eval(r["design"])
        for gi in range(int(r["ngraphs"])):
            g = graphs.make(r["graph"], gi)
            om = outcomes.OutcomeModel(g, seed=gi, **resp)
            rows.append(dict(cell=r["cell"], gi=gi, n=g.n, dmean=g.deg.mean(), dmax=g.deg.max(), **htpred.stats(g.deg, des["p"], om, tuple(KMAP))))
    return pd.DataFrame(rows)


def _paired_mse(e1, e0, rng, n_boot=400):
    ok = np.isfinite(e1) & np.isfinite(e0)
    if ok.sum() < 20:
        return np.nan, np.nan, np.nan, int(ok.sum())
    a, b = e1[ok] ** 2, e0[ok] ** 2
    idx = rng.integers(0, ok.sum(), (n_boot, ok.sum()))
    rb = a[idx].mean(1) / b[idx].mean(1)
    return a.mean() / b.mean(), np.quantile(rb, .025), np.quantile(rb, .975), int(ok.sum())


def h3_cells(suite="h3ho", insample=False):
    """H3': one row per cell. Prediction (from graph, outcomes, design; nothing fitted): N_e per arm, P_def, V_H = s1^2/N_e^1 + s0^2/N_e^0,
    REG-L MSE = B^2 + V_sand (B exact projection, V_sand Monte Carlo sandwich), predicted winner.  Measurement: defined share of strict Hajek, mean
    exposed counts, paired MSE ratio HJ0/L on the replicates where HJ0 is defined (bootstrap CI), measured winner (protocol: analysis_plan.md)."""
    reps, gr, th, cfg = A.load(suite)
    st = _insample_stats(cfg) if insample else gr
    cf = _cfg_full(cfg)
    tp = _theory_per_graph(th)
    tp = tp[tp["est"] == "L"][["cell", "gi", "bias_exact", "bias_th_mc", "V_sand"]]
    rng = np.random.default_rng(0)
    pg = st.merge(tp, on=["cell", "gi"], how="left")
    pg["B"] = pg["bias_exact"].fillna(pg["bias_th_mc"])
    pg["mse_L_pred"] = pg["B"] ** 2 + pg["V_sand"]
    cols = [c for c in pg.columns if c.startswith(("Ne1_", "Ne0_", "Pdef_", "Vbrief_", "Vpois_", "Mrare_"))] + ["s1sq", "s0sq", "n", "dmean", "dmax", "B", "V_sand", "mse_L_pred"]
    pc = pg.groupby("cell")[cols].mean().reset_index()
    pc["s_noise"] = np.sqrt(pc["s1sq"])
    pc["B_abs"] = pc["B"].abs()
    pc["N_e_min"] = np.minimum(pc["Ne1_k0"], pc["Ne0_k0"])
    pc["s_over_B"] = np.where(pc["B_abs"] > 1e-9, pc["s_noise"] / pc["B_abs"], np.inf)
    pc["ratio_pred"] = pc["Vbrief_k0"] / pc["mse_L_pred"]
    pc["ratio_pred_pois"] = pc["Vpois_k0"] / pc["mse_L_pred"]
    pc["pred_winner"] = np.where((pc["Pdef_k0"] >= .5) & (pc["Vbrief_k0"] < pc["mse_L_pred"]), "Hajek", "REG-L")
    pc["pred_winner_pois"] = np.where((pc["Pdef_k0"] >= .5) & (pc["Vpois_k0"] < pc["mse_L_pred"]), "Hajek", "REG-L")
    pc["borderline"] = (pc["ratio_pred"] > 1 / 1.25) & (pc["ratio_pred"] < 1.25)
    # kappa' rule: smallest kappa' in the grid with min-arm N_e >= 25 (else the largest)
    rule = []
    for _, r in pc.iterrows():
        ks = [k for k in KMAP if min(r[f"Ne1_k{int(round(k * 100))}"], r[f"Ne0_k{int(round(k * 100))}"]) >= NE_MIN_RULE]
        rule.append(min(ks) if ks else max(KMAP))
    pc["kappa_rule"] = rule
    meas = []
    for cell, g in reps.groupby("cell"):
        tau = g["tau"].to_numpy(float)
        eL = g["L"].to_numpy(float) - tau
        row = dict(cell=cell, R=len(g), rmse_L=np.sqrt(np.mean(eL ** 2)), nrmse_L=np.sqrt(np.mean(eL ** 2)) / S_NORM)
        if "nfull_HJ0" in g:
            row["def_meas"] = float(np.mean(np.isfinite(g["HJ0"])))
            row["nfull_meas"], row["nnone_meas"] = float(g["nfull_HJ0"].mean()), float(g["nnone_HJ0"].mean())
        r, lo, hi, k = _paired_mse(g["HJ0"].to_numpy(float) - tau, eL, rng)
        row.update(mse_ratio=r, mse_ratio_lo=lo, mse_ratio_hi=hi, n_def=k)
        row["mse_H"] = np.nanmean((g["HJ0"].to_numpy(float) - tau) ** 2)
        row["mse_L_def"] = np.nanmean(np.where(np.isfinite(g["HJ0"]), eL ** 2, np.nan))
        for e in KMAP.values():
            if e in g and not insample:
                rr, rl, rh, kk = _paired_mse(g[e].to_numpy(float) - tau, eL, rng)
                row[f"ratio_{e}"], row[f"ratio_{e}_lo"], row[f"ratio_{e}_hi"] = rr, rl, rh
                row[f"def_{e}"] = float(np.mean(np.isfinite(g[e])))
                row[f"rmse_{e}"] = float(np.sqrt(np.nanmean((g[e].to_numpy(float) - tau) ** 2)))
        for e in ("O", "Q", "DM", "HT0"):
            if e in g:
                row[f"rmse_{e}"] = float(np.sqrt(np.nanmean((g[e].to_numpy(float) - tau) ** 2)))
        meas.append(row)
    out = pc.merge(pd.DataFrame(meas), on="cell").merge(cf[["cell", "graph", "fam", "rname", "sig", "design_p"]], on="cell")
    ok = out["def_meas"] >= .5
    out["meas_winner"] = np.where(~ok | (out["mse_ratio_lo"] > 1), "REG-L", np.where(out["mse_ratio_hi"] < 1, "Hajek", "tie"))
    out["decisive"] = out["meas_winner"] != "tie"
    out["agree"] = out["pred_winner"] == out["meas_winner"]
    out["agree_pois"] = out["pred_winner_pois"] == out["meas_winner"]
    if not insample:      # practical HT: kappa' rule and oracle-best among the four, paired against REG-L
        rr = []
        for _, r in out.iterrows():
            nm = {k: KMAP[k] for k in KMAP}
            rule_e = nm[r["kappa_rule"]]
            cand = {e: r.get(f"ratio_{e}") for e in KMAP.values()}
            cand = {e: v for e, v in cand.items() if np.isfinite(v)}
            best = min(cand, key=cand.get) if cand else None
            rr.append(dict(cell=r["cell"], est_rule=rule_e, ratio_rule=r.get(f"ratio_{rule_e}"), ratio_rule_lo=r.get(f"ratio_{rule_e}_lo"),
                           ratio_rule_hi=r.get(f"ratio_{rule_e}_hi"), est_oracle=best, ratio_oracle=cand.get(best, np.nan)))
        out = out.merge(pd.DataFrame(rr), on="cell")
    out["group"] = "in-sample" if insample else "held-out"
    return out


def h3_heldout():
    ho = h3_cells("h3ho")
    ins = pd.concat([h3_cells(s, True) for s in ("spineD", "cross", "spineP")], ignore_index=True)
    return pd.concat([ho, ins], ignore_index=True)


def h3_summary():
    """Agreement of predicted and measured winner, defined-share and exposed-count checks, slope of measured on predicted log MSE ratio."""
    d = pd.read_csv(os.path.join(OUT, "h3_heldout.csv")) if os.path.exists(os.path.join(OUT, "h3_heldout.csv")) else h3_heldout()
    rows = []
    for grp, gg in d.groupby("group"):
        for fam in ["ALL"] + sorted(gg["fam"].unique()):
            x = gg if fam == "ALL" else gg[gg["fam"] == fam]
            dec = x[x["decisive"]]
            hd = x[x["def_meas"] >= .5]
            big = x[x["Ne1_k0"].clip(upper=1e9) >= 5]
            ne1 = (x["nfull_meas"] / x["Ne1_k0"])[x["Ne1_k0"] >= 5]
            ne0 = (x["nnone_meas"] / x["Ne0_k0"])[x["Ne0_k0"] >= 5]
            sl = np.polyfit(np.log(hd["ratio_pred"]), np.log(hd["mse_ratio"]), 1) if len(hd) > 5 else (np.nan, np.nan)
            r2 = np.corrcoef(np.log(hd["ratio_pred"]), np.log(hd["mse_ratio"]))[0, 1] ** 2 if len(hd) > 5 else np.nan
            nb = dec[~dec["borderline"]]
            rows.append(dict(group=grp, fam=fam, cells=len(x), decisive=len(dec), ties=int((~x["decisive"]).sum()),
                             hajek_wins_meas=int((x["meas_winner"] == "Hajek").sum()), hajek_wins_pred=int((x["pred_winner"] == "Hajek").sum()),
                             accuracy=dec["agree"].mean() if len(dec) else np.nan, n_nonborderline=len(nb),
                             accuracy_nonborderline=nb["agree"].mean() if len(nb) else np.nan,
                             accuracy_pois=dec["agree_pois"].mean() if len(dec) else np.nan,
                             pdef_within_015=float((np.abs(x["Pdef_k0"] - x["def_meas"]) <= .15).mean()),
                             ne1_ratio_median=ne1.median(), ne1_within15=float((np.abs(ne1 - 1) <= .15).mean()) if len(ne1) else np.nan,
                             ne0_ratio_median=ne0.median(), ne0_within15=float((np.abs(ne0 - 1) <= .15).mean()) if len(ne0) else np.nan,
                             n_def50=len(hd), slope_logratio=sl[0], intercept_logratio=sl[1], r2_logratio=r2))
    return pd.DataFrame(rows)


def h3_regime():
    d = pd.read_csv(os.path.join(OUT, "h3_heldout.csv")) if os.path.exists(os.path.join(OUT, "h3_heldout.csv")) else h3_heldout()
    keep = ["group", "cell", "fam", "graph", "rname", "sig", "design_p", "n", "dmean", "N_e_min", "Ne1_k0", "Ne0_k0", "Pdef_k0", "def_meas", "s_noise", "B",
            "s_over_B", "V_sand", "Vbrief_k0", "mse_L_pred", "ratio_pred", "mse_ratio", "mse_ratio_lo", "mse_ratio_hi", "pred_winner", "meas_winner", "borderline"]
    return d[keep]


def h3_practical():
    """Practical Horvitz-Thompson/Hajek (relaxed exposure) against REG-L on the held-out cells: the declared kappa' rule and the oracle-best of the four
    (oracle is optimistic: it picks the best of four after seeing the data).  `rule_wins` = the bootstrap CI of the paired MSE ratio lies below 1."""
    d = pd.read_csv(os.path.join(OUT, "h3_heldout.csv")) if os.path.exists(os.path.join(OUT, "h3_heldout.csv")) else h3_heldout()
    d = d[d["group"] == "held-out"].copy()
    d["rule_wins"] = d["ratio_rule_hi"] < 1
    d["rule_loses"] = d["ratio_rule_lo"] > 1
    d["oracle_wins"] = d["ratio_oracle"] < 1
    d["strict_wins"] = d["meas_winner"] == "Hajek"
    rows = []
    for fam in ["ALL"] + sorted(d["fam"].unique()):
        x = d if fam == "ALL" else d[d["fam"] == fam]
        rows.append(dict(fam=fam, cells=len(x), strict_wins=int(x["strict_wins"].sum()), rule_wins=int(x["rule_wins"].sum()), rule_loses=int(x["rule_loses"].sum()),
                         oracle_wins=int(x["oracle_wins"].sum()), median_ratio_rule=x["ratio_rule"].median(), median_ratio_oracle=x["ratio_oracle"].median(),
                         share_strict_defined_ge50=float((x["def_meas"] >= .5).mean()),
                         kappa_rule_mix=";".join(f"{k}:{int(v)}" for k, v in x["kappa_rule"].value_counts().sort_index().items())))
    return pd.DataFrame(rows)


def h3_rprime():
    """Rule R' = {min-arm N_e >= 25 and sigma/B <= 2 => Hajek, else REG-L}, stated from the held-out regime map (Brief rev. 6) and scored without tuning on the
    250 in-sample cells (spineD, cross, spineP), which were not used to state it.  The held-out rows are the cells it was read from (reference only); the
    declared rule of H3' (Phi>=.5 and V_brief<MSE_L) is scored on the same cells for comparison.  Ties (CI of the paired MSE ratio straddles 1) are
    counted separately and excluded from the accuracy."""
    d = pd.read_csv(os.path.join(OUT, "h3_heldout.csv")) if os.path.exists(os.path.join(OUT, "h3_heldout.csv")) else h3_heldout()
    d = d.copy()
    d["R_pred"] = np.where((d["N_e_min"] >= 25) & (d["s_over_B"] <= 2), "Hajek", "REG-L")
    d["family"] = np.where(d["group"] == "in-sample", d["cell"].str.split(".").str[0], d["fam"])
    rows = []
    for grp in ["in-sample", "held-out"]:
        for fam in ["ALL"] + sorted(d.loc[d["group"] == grp, "family"].unique()):
            x = d[(d["group"] == grp) & ((d["family"] == fam) | (fam == "ALL"))]
            dec = x[x["meas_winner"].isin(["Hajek", "REG-L"])]
            for rule, col in [("R'", "R_pred"), ("H3' declared", "pred_winner")]:
                tp = int(((dec[col] == "Hajek") & (dec["meas_winner"] == "Hajek")).sum())
                fp = int(((dec[col] == "Hajek") & (dec["meas_winner"] == "REG-L")).sum())
                fn = int(((dec[col] == "REG-L") & (dec["meas_winner"] == "Hajek")).sum())
                tn = int(((dec[col] == "REG-L") & (dec["meas_winner"] == "REG-L")).sum())
                rows.append(dict(group=grp, family=fam, rule=rule, cells=len(x), ties=int((x["meas_winner"] == "tie").sum()), decisive=len(dec), hajek_wins=tp + fn,
                                 pred_hajek=tp + fp, true_pos=tp, false_pos=fp, false_neg=fn, true_neg=tn, accuracy=(tp + tn) / max(len(dec), 1)))
    return pd.DataFrame(rows)


def variance_se(suite="cover", only=None, estimators=(("L", ("iid", "hc", "boot")), ("O", ("iid", "hc")))):
    """Data-side variance (Brief rev. 6 item 3): the estimated s.e. against the true sd of the estimator over assignments.  For every cell and
    estimator, sd = sqrt(mean over graph draws of the variance over replicates) (design-only variability, the quantity the intervals are for);
    ratio_rms = sqrt(mean se^2)/sd and ratio_med = median(se)/sd for each s.e. type; n_eff = n (se_iid/sd)^2 is the number of independent units
    that would give the true sd under the iid formula (HC likewise)."""
    reps, gr, th, cfg = A.load(suite)
    if only:
        reps = reps[reps["cell"].str.startswith(only)]; cfg = cfg[cfg["cell"].str.startswith(only)]; gr = gr[gr["cell"].str.startswith(only)]
    c = _cfg_cols(cfg).set_index("cell")
    nn = gr.groupby("cell")["n"].mean()
    rows = []
    for cell, g in reps.groupby("cell"):
        for est, kinds in estimators:
            if est not in g or est == "O" and "se_iid_O" not in g:
                continue
            sd = np.sqrt(g.groupby("gi")[est].var().mean())
            row = dict(cell=cell, est=est, n=float(nn[cell]), sd_true=sd, **{k: c.loc[cell, k] for k in ("graph", "rname", "sig", "design_type", "design_p")})
            for k in kinds:
                col = f"se_{k}_{est}"
                if col not in g:
                    continue
                se = g[col].to_numpy(float)
                row[f"ratio_rms_{k}"] = np.sqrt(np.nanmean(se ** 2)) / sd
                row[f"ratio_med_{k}"] = np.nanmedian(se) / sd
                if k in ("iid", "hc"):
                    row[f"neff_{k}"] = row["n"] * row[f"ratio_rms_{k}"] ** 2
                    row[f"neff_frac_{k}"] = row[f"ratio_rms_{k}"] ** 2
            rows.append(row)
    return pd.DataFrame(rows)


def variance_se_summary():
    """Median (and range) of the s.e./sd ratios by interval type, estimator, response class and sample size (cover suite, Bernoulli) and by design
    (h9x coverage cells: Bernoulli vs cluster-level p)."""
    a = variance_se("cover"); a["suite"] = "cover"
    b = variance_se("h9x", only="h9x.cov."); b["suite"] = "h9x"
    d = pd.concat([a, b], ignore_index=True)
    d["design"] = np.where(d["design_type"] == "cbern", "cbern", "bern")
    d["gclass"] = np.where(d["graph"].str.startswith("stanford") | d["graph"].str.startswith("ego"), "real", d["graph"].str.split(":").str[0])
    d["nbin"] = pd.cut(d["n"], [0, 1500, 5000, 20000], labels=["<=1.5k", "1.5-5k", ">5k"]).astype(str)
    cols = [c for c in d.columns if c.startswith("ratio_rms_") or c.startswith("neff_frac_")]
    out = []
    for keys, x in d.groupby(["suite", "est", "design", "rname", "nbin"]):
        r = dict(zip(["suite", "est", "design", "rname", "nbin"], keys)); r["cells"] = len(x)
        for c_ in cols:
            r[c_ + "_med"] = x[c_].median(); r[c_ + "_min"] = x[c_].min(); r[c_ + "_max"] = x[c_].max()
        out.append(r)
    return pd.DataFrame(out)


def pstar_pred():
    """Predicted zeros of the REG-L bias in p (Brief rev. 6 item 4), from the exact projection under Bernoulli(p) on the degree sequences of the three
    graph draws of the `pstar` cells (no fitting, no replicates): the bias is evaluated on a grid of p (step .005) and its sign changes are located by
    linear interpolation.  Written before the cells are run."""
    from . import suites, run, theory as T
    rows = []
    for c in suites.pstar():
        if not c["cell"].endswith(".p0.5"):
            continue
        for gi in range(c["ngraphs"]):
            g, om, des, ctx = run.build(c, gi)
            ps = np.round(np.arange(0.05, 0.9501, 0.005), 3)
            b = np.array([T.exact_bernoulli(ctx.deg, p, om.kind, om.par, om.beta, om.gamma, "L")["bias"] for p in ps])
            roots = [float(ps[i] - b[i] * (ps[i + 1] - ps[i]) / (b[i + 1] - b[i])) for i in range(len(ps) - 1) if b[i] * b[i + 1] < 0]
            rows.append(dict(rname=c["rname"], gi=gi, n_roots=len(roots), roots=";".join(f"{r:.4f}" for r in roots),
                             bias_p10=float(b[np.argmin(abs(ps - .1))]), bias_p90=float(b[np.argmin(abs(ps - .9))])))
    return pd.DataFrame(rows)


def pstar():
    """Measured sign changes of the REG-L bias in p (suite `pstar`) against pstar_pred: measured bias(p) with its MC s.e. (cell mean over three graph draws),
    zeros by linear interpolation between adjacent grid points, and a parametric bootstrap (bias ~ N(measured, se), 2000 draws) for the interval."""
    reps, gr, th, cfg = A.load("pstar")
    m = A.est_metrics(reps, S_NORM)
    m = m[m["est"] == "L"].merge(_cfg_cols(cfg)[["cell", "rname", "design_p"]], on="cell")
    ex = th[th["feature"].str.startswith("exact:")].groupby("cell")["bias_exact"].mean().rename("bias_exact").reset_index()
    m = m.groupby("cell").agg(bias=("bias", "mean"), bias_se=("bias_se", lambda x: np.sqrt((x ** 2).mean() / len(x)))).reset_index().merge(
        _cfg_cols(cfg)[["cell", "rname", "design_p"]], on="cell").merge(ex, on="cell", how="left")
    pr = pstar_pred() if not os.path.exists(os.path.join(OUT, "pstar_pred.csv")) else pd.read_csv(os.path.join(OUT, "pstar_pred.csv"))
    rng = np.random.default_rng(0)

    def zeros(p, b):
        return [float(p[i] - b[i] * (p[i + 1] - p[i]) / (b[i + 1] - b[i])) for i in range(len(p) - 1) if b[i] * b[i + 1] < 0]

    rows = []
    for rn, x in m.groupby("rname"):
        x = x.sort_values("design_p"); p = x["design_p"].to_numpy(float); b = x["bias"].to_numpy(float); se = x["bias_se"].to_numpy(float)
        zm = zeros(p, b)
        zp = [float(v) for s in pr.loc[pr["rname"] == rn, "roots"] for v in str(s).split(";") if v]
        zp_m = [np.mean([float(v) for v in str(s).split(";") if v]) for s in pr.loc[pr["rname"] == rn, "roots"] if str(s)]
        boots = [zeros(p, b + se * rng.standard_normal(len(p))) for _ in range(2000)]
        k = len(zm)
        bb = np.array([z for z in boots if len(z) == k]) if k else np.zeros((0, 0))
        rows.append(dict(rname=rn, n_roots_measured=k, roots_measured=";".join(f"{v:.3f}" for v in zm),
                         roots_boot_lo=";".join(f"{v:.3f}" for v in np.percentile(bb, 2.5, 0)) if len(bb) else "",
                         roots_boot_hi=";".join(f"{v:.3f}" for v in np.percentile(bb, 97.5, 0)) if len(bb) else "",
                         boot_share_same_count=len(bb) / 2000, n_roots_predicted=int(pr.loc[pr["rname"] == rn, "n_roots"].median()),
                         roots_predicted=";".join(f"{np.mean(v):.3f}" for v in zip(*[[float(t) for t in str(s).split(";") if t] for s in pr.loc[pr["rname"] == rn, "roots"]])) if pr.loc[pr["rname"] == rn, "n_roots"].nunique() == 1 and k >= 0 else "",
                         max_abs_bias_diff=float(np.nanmax(np.abs(x["bias"] - x["bias_exact"])))))
    return pd.DataFrame(rows)


def h9y_se(suite="h9y"):
    """H9' follow-up (Brief rev. 6 items a and c), suite h9y.  Per cell (graph, response, design): conditioning of the regressors of REG-L (mean over
    replicates of corr(z, g), VIF, condition number, sd(g)); the direct and spillover coefficients (mean, MC sd over assignments) with the mean HC0 and
    cluster-robust s.e. as ratios to that sd; and the s.e. of the GATE estimate of REG-L (HC0, iid, CR1 with design clusters, block bootstrap) and of REG-Q (CR1)
    as the ratio root-mean-square(s.e.) / MC sd over the design (sd = sqrt of the mean over graph draws of the variance over replicates)."""
    reps, gr, th, cfg = A.load(suite)
    cf = _h9_design_cols(cfg).set_index("cell")
    g1 = gr.groupby("cell").agg(n=("n", "mean"), K=("K", "mean")).reset_index().set_index("cell")
    rows = []
    for cell, g in reps.groupby("cell"):
        r = dict(cell=cell, graph=cf.loc[cell, "graph"], rname=cf.loc[cell, "rname"], des=cf.loc[cell, "des"], width=cf.loc[cell, "width"], K=g1.loc[cell, "K"], n=g1.loc[cell, "n"])
        for c in ("rho_zg", "vif_zg", "cond_zg", "sd_g_clr"):
            r[c] = g[c].mean()
        for est, cols in (("L", ("iid", "hc", "cr", "boot")), ("Q", ("cr",))):
            sd = np.sqrt(g.groupby("gi")[est].var().mean())
            r[f"sd_{est}"] = sd
            for k in cols:
                se = g[f"se_{k}_{est}"].to_numpy(float)
                r[f"ratio_{k}_{est}"] = np.sqrt(np.nanmean(se ** 2)) / sd
        for lab in ("z", "g"):
            sdb = np.sqrt(g.groupby("gi")[f"b_{lab}"].var().mean())
            r[f"b_{lab}_mean"] = g[f"b_{lab}"].mean(); r[f"b_{lab}_sd"] = sdb
            for k in ("hc", "cr"):
                r[f"ratio_{k}_b{lab}"] = np.sqrt(np.nanmean(g[f"se_{k}_b{lab}"].to_numpy(float) ** 2)) / sdb
        rows.append(r)
    return pd.DataFrame(rows)


def h9_biasse():
    """H9' follow-up (Brief rev. 6 item d): is the data-based bias estimate identified once the exposure support is wide?  Bias estimate b_hat = REG-Q - REG-L
    (estimated extrapolation bias of REG-L under a quadratic response).  Per cell of the declared h9 grid (REG-L and REG-Q): the true bias of REG-L (exact
    projection by Monte Carlo over the design), the mean and the MC sd over assignments of b_hat (the standard error of the bias estimate), the ratio
    sd(b_hat) / |bias| (> 1: the estimate cannot tell the bias from zero), and the delta-method s.e. of the quadratic term scaled to the corner
    (se_c2 (gbar^2 + (1 - gbar)^2), the quantity the bias-aware interval uses), next to the exposure support (sd of g)."""
    reps, gr, th, cfg = A.load("h9")
    cf = _h9_design_cols(cfg).set_index("cell")
    tp = _theory_per_graph(th)
    bl = tp[tp["est"] == "L"].groupby("cell")["bias_th_mc"].mean()
    rows = []
    for cell, g in reps.groupby("cell"):
        if "Q" not in g or cell not in bl.index:
            continue
        db = (g["Q"] - g["L"]).to_numpy(float)
        sdb = np.sqrt(pd.Series(db).groupby(g["gi"].to_numpy()).var().mean())
        gb = g["gbar"].mean()
        rows.append(dict(cell=cell, graph=cf.loc[cell, "graph"], rname=cf.loc[cell, "rname"], des=cf.loc[cell, "des"], width=cf.loc[cell, "width"], res=cf.loc[cell, "res"],
                         tier=cf.loc[cell, "tier"], K=gr[gr["cell"] == cell]["K"].mean(), bias_true=bl[cell], bhat_mean=float(np.nanmean(db)), bhat_sd=sdb,
                         ratio_sd_over_bias=sdb / abs(bl[cell]) if abs(bl[cell]) > 1e-9 else np.nan,
                         se_bound=float(g["se_c2"].mean() * (gb ** 2 + (1 - gb) ** 2)), bound_mean=float(g["bound_c"].mean()), sd_g=float(g["sd_g"].mean())))
    return pd.DataFrame(rows)


def h3_hajek_var():
    """EXPLORATORY (post hoc, not in the declared protocol).  Why the Brief's s^2/N_e under-predicts the variance of the strict Hajek estimator: bias and
    variance of HJ0 over the replicates where it is defined, against V_brief (equal weights) and V_pois (inverse-probability weights, units with pi < 1/900
    left out; `Mrare` is the expected number of such units that are selected)."""
    d = pd.read_csv(os.path.join(OUT, "h3_heldout.csv")) if os.path.exists(os.path.join(OUT, "h3_heldout.csv")) else h3_heldout()
    d = d[d["group"] == "held-out"]
    rows = []
    for _, r in d.iterrows():
        g = pd.read_parquet(os.path.join(A.ROOT, "h3ho", r["cell"] + ".reps.parquet"))
        e = g["HJ0"].to_numpy(float) - g["tau"].to_numpy(float)
        ok = np.isfinite(e)
        if ok.sum() < 20:
            continue
        rows.append(dict(cell=r["cell"], fam=r["fam"], n_def=int(ok.sum()), bias_H=e[ok].mean(), var_H=e[ok].var(), Vbrief=r["Vbrief_k0"], Vpois=r["Vpois_k0"],
                         Mrare=r["Mrare_k0"], dmean=r["dmean"], dmax=r["dmax"]))
    o = pd.DataFrame(rows)
    o["bias2_share"] = o["bias_H"] ** 2 / (o["bias_H"] ** 2 + o["var_H"])
    o["log_var_over_Vbrief"] = np.log(o["var_H"] / o["Vbrief"])
    o["log_var_over_Vpois"] = np.log(o["var_H"] / o["Vpois"])
    return o


# ---------------------------------------------------------------- H9' (Brief rev. 5): cluster-level treatment probabilities
H9_EST = ["L", "Q", "O"]


def _h9_design_cols(cfg):
    """Design label and width of every cell: Bernoulli (width 0), cluster-level p (cbern, width b - a), GCR, pooled two-period Bernoulli."""
    cf = _cfg_full(cfg)
    pan = cfg["panel"].map(lambda s: ast.literal_eval(s) if isinstance(s, str) else None) if "panel" in cfg else pd.Series([None] * len(cfg), index=cfg.index)
    kind, width, p1, p2 = [], [], [], []
    for (_, r), pn in zip(cf.iterrows(), pan):
        if pn is not None:
            kind.append("two-period"); width.append(pn["ps"][1] - pn["ps"][0]); p1.append(pn["ps"][0]); p2.append(pn["ps"][1])
        elif r["design_type"] in ("cbern", "ctwo"):
            kind.append(r["design_type"]); width.append(r["des_b"] - r["des_a"]); p1.append(r["des_a"]); p2.append(r["des_b"])
        else:
            kind.append(r["design_type"]); width.append(0.0); p1.append(np.nan); p2.append(np.nan)
    cf["des"] = kind; cf["width"] = width; cf["p_lo"] = p1; cf["p_hi"] = p2
    cf["res"] = np.where(cf["des"].isin(["cbern", "ctwo", "gcr"]), cf["gcr_res"].fillna(1.0), np.nan)
    return cf


def h9_cells(suites=(("h9", None), ("h9x", "h9x.")), out_extra=False):
    """H9': cell x estimator table of suites h9 (grids A-C) and the two-period comparators of h9x.  Per cell and estimator (REG-L, REG-Q, REG-O): measured bias
    (+ MC SE), SD, RMSE (+ SE), nRMSE; the prediction without fitting: Monte Carlo projection bias over the design (mean of two independent
    2000-draw runs; `bias_pred_err` = their half-difference, the MC error of the prediction) and the sandwich SD; z = (measured - predicted) /
    sqrt(bias_se^2 + bias_pred_err^2).  Exposure support and the quadratic coefficient (suite `CURV` columns): sd of g, 1%-99% range, mean and
    sampling SD of c2, mean classical s.e. of c2, mean Mhat; K (realised number of clusters) and the cut fraction."""
    parts = []
    for suite, pref in suites:
        reps, gr, th, cfg = A.load(suite)
        if suite == "h9x":                    # comparators only; interval cells go to h9_coverage
            keep = cfg[cfg["panel"].map(lambda s: isinstance(s, str) and s != "None")]["cell"]
            reps, gr, th, cfg = reps[reps["cell"].isin(keep)], gr[gr["cell"].isin(keep)], th, cfg[cfg["cell"].isin(keep)]
        if not len(reps):
            continue
        m = A.est_metrics(reps, S_NORM)
        m = m[m["est"].isin(H9_EST)]
        if len(th):
            tp = _theory_per_graph(th)
            mc = tp[["cell", "gi", "est", "bias_th_mc", "V_sand"]]
            thb = th[th["feature"].str.startswith("mcb:")].copy()
            thb["est"] = thb["feature"].str.split(":").str[1]
            thb = thb[["cell", "gi", "est", "bias"]].rename(columns={"bias": "bias_mcb"})
            m = m.merge(mc, on=["cell", "gi", "est"], how="left").merge(thb, on=["cell", "gi", "est"], how="left")
            m["bias_pred_gi"] = m[["bias_th_mc", "bias_mcb"]].mean(1)
            m["err_gi"] = (m["bias_th_mc"] - m["bias_mcb"]).abs() / 2
            m["V_sand"] = m["V_sand"]
        else:
            for c in ("bias_th_mc", "V_sand", "bias_mcb", "bias_pred_gi", "err_gi"):
                m[c] = np.nan
        # REG-Q has no second Monte Carlo run: its prediction error is taken from REG-L's run of the same cell and graph draw (same design draws)
        errL = m[m["est"] == "L"].set_index(["cell", "gi"])["err_gi"]
        mq = m["est"] == "Q"
        m.loc[mq, "err_gi"] = [errL.get((c, g), np.nan) for c, g in zip(m.loc[mq, "cell"], m.loc[mq, "gi"])]
        m["bias_pred_gi"] = np.where(mq & m["bias_mcb"].isna(), m["bias_th_mc"], m["bias_pred_gi"])
        agg = m.groupby(["cell", "est"]).agg(
            R=("R", "sum"), ng=("gi", "nunique"), bias=("bias", "mean"), bias_se=("bias_se", lambda x: np.sqrt((x ** 2).mean() / len(x))),
            bias_gsd=("bias", "std"), sd=("sd", "mean"), rmse=("rmse", "mean"), rmse_se=("rmse_se", lambda x: np.sqrt((x ** 2).mean() / len(x))),
            nrmse=("nrmse", "mean"), bias_pred=("bias_pred_gi", "mean"), bias_pred_err=("err_gi", lambda x: np.sqrt((x ** 2).mean() / len(x))),
            sd_pred=("V_sand", lambda x: np.sqrt(x.mean()))).reset_index()
        agg["z_bias"] = (agg["bias"] - agg["bias_pred"]) / np.sqrt(agg["bias_se"] ** 2 + agg["bias_pred_err"] ** 2)
        agg["sd_ratio"] = agg["sd"] / agg["sd_pred"]
        cf = _h9_design_cols(cfg)
        out = agg.merge(cf, on="cell", how="left")
        g1 = gr.groupby("cell").agg(n=("n", "mean"), dmean=("dmean", "mean"), cut=("cut", "mean"), K=("K", "mean")).reset_index()
        out = out.merge(g1, on="cell", how="left")
        if "sd_g" in reps:
            cv = reps.groupby(["cell", "gi"]).agg(sd_g=("sd_g", "mean"), g_q01=("g_q01", "mean"), g_q99=("g_q99", "mean"), c2=("c2", "mean"), c2_sd=("c2", "std"),
                                                  se_c2=("se_c2", "mean"), mhat=("mhat", "mean"), gbar=("gbar", "mean")).reset_index()
            cv = cv.groupby("cell").mean(numeric_only=True).drop(columns="gi").reset_index()
            out = out.merge(cv, on="cell", how="left")
        parts.append(out)
    return pd.concat(parts, ignore_index=True)


def h9y_cells():
    """H9' follow-up added after the declaration (suite h9y): same columns as h9_cells, for the two-point law and the cluster-robust s.e. cells."""
    return h9_cells((("h9y", None),))


def h9_effects(src="h9_cells"):
    """H9': every non-Bernoulli cell against the Bernoulli(.5) cell of the same graph, response, noise and estimator: |bias| and its reduction (with
    SE), SD ratio, RMSE difference (RMSE(design) - RMSE(Bernoulli), delta-method SE) and whether it is an improvement (< -2 SE) or a loss (> 2 SE)."""
    d = pd.read_csv(os.path.join(OUT, src + ".csv")) if os.path.exists(os.path.join(OUT, src + ".csv")) else TABLES[src]()
    # the SBM k = 40 cell is run twice (grid A `sbm`, grid B `sbmk40`, independent assignment draws): a design cell is compared with the Bernoulli cell of its own grid
    d = d.assign(grid=d["cell"].str.split(".").str[1].str.startswith("sbmk"))
    b = d[d["des"] == "bern"].set_index(["graph", "rname", "sig", "est", "grid"])
    rows = []
    for _, r in d[d["des"] != "bern"].iterrows():
        k = (r["graph"], r["rname"], r["sig"], r["est"], r["grid"])
        if k not in b.index:
            continue
        o = b.loc[k]
        ab, ad = abs(o["bias"]), abs(r["bias"])
        se_ab = np.hypot(o["bias_se"], r["bias_se"])
        drm = r["rmse"] - o["rmse"]
        se_rm = np.hypot(o["rmse_se"], r["rmse_se"])
        rows.append(dict(cell=r["cell"], base=o["cell"], graph=r["graph"], rname=r["rname"], sig=r["sig"], est=r["est"], des=r["des"], width=r["width"], res=r["res"],
                         tier=r["tier"], n=r["n"], K=r["K"], cut=r["cut"], bias=r["bias"], bias_bern=o["bias"], abs_bias_reduction=ab - ad,
                         abs_bias_reduction_se=se_ab, rel_reduction=(ab - ad) / ab if ab > 1e-9 else np.nan, sd=r["sd"], sd_bern=o["sd"],
                         sd_ratio_to_bern=r["sd"] / o["sd"], rmse=r["rmse"], rmse_bern=o["rmse"], rmse_diff=drm, rmse_diff_se=se_rm,
                         rmse_ratio=r["rmse"] / o["rmse"], verdict=("improves" if drm < -2 * se_rm else ("worse" if drm > 2 * se_rm else "no difference")),
                         bias_pred=r["bias_pred"], z_bias=r["z_bias"]))
    return pd.DataFrame(rows)


def h9_summary():
    """H9'(i): measured vs predicted bias over the cluster-p cells of the declared grids (slope, R^2, share within max(3 combined SE, 10% of |pred|)),
    per estimator and over Bernoulli and GCR cells as references; H9'(ii)/(iii): how often the design reduces |bias| beyond 3 SE and how often RMSE improves."""
    d = pd.read_csv(os.path.join(OUT, "h9_cells.csv")) if os.path.exists(os.path.join(OUT, "h9_cells.csv")) else h9_cells()
    e = pd.read_csv(os.path.join(OUT, "h9_effects.csv")) if os.path.exists(os.path.join(OUT, "h9_effects.csv")) else h9_effects()
    rows = []
    for des in ["cbern", "bern", "gcr"]:
        for est in ["L", "Q", "O"]:
            x = d[(d["des"] == des) & (d["est"] == est) & d["bias_pred"].notna()]
            if len(x) < 5:
                continue
            sl, ic = np.polyfit(x["bias_pred"], x["bias"], 1)
            # Cells with a single Monte Carlo projection run (grid C, GCR, REG-Q without a second run) have no measured prediction error (NaN): the
            # criterion is scored on the cells that have one (`share_within`, `cells_two_runs`) and on all cells with the missing error set to the median of the
            # cells that have one (`share_within_all`).  (The first version of this table counted NaN tolerances as failures: corrected 2026-11-29.)
            e0 = x["bias_pred_err"].fillna(x["bias_pred_err"].median() if x["bias_pred_err"].notna().any() else x["bias_pred_err"].fillna(0).median())
            tol = np.maximum(3 * np.hypot(x["bias_se"], x["bias_pred_err"]), 0.1 * x["bias_pred"].abs())
            tol_all = np.maximum(3 * np.hypot(x["bias_se"], e0), 0.1 * x["bias_pred"].abs())
            hit = np.abs(x["bias"] - x["bias_pred"]) <= tol
            two = x["bias_pred_err"].notna()
            rows.append(dict(part="i_bias_prediction", des=des, est=est, cells=len(x), cells_two_runs=int(two.sum()), slope=sl, intercept=ic,
                             r2=np.corrcoef(x["bias_pred"], x["bias"])[0, 1] ** 2, share_within=float(hit[two].mean()) if two.any() else np.nan,
                             share_within_all=float((np.abs(x["bias"] - x["bias_pred"]) <= tol_all).mean()),
                             median_abs_diff=float((x["bias"] - x["bias_pred"]).abs().median()), share_z3=float((x["z_bias"].abs() <= 3)[two].mean()) if two.any() else np.nan,
                             median_sd_ratio=float(x["sd_ratio"].median())))
    for des in ["cbern", "gcr", "two-period"]:
        for est in ["L", "Q", "O"]:
            x = e[(e["des"] == des) & (e["est"] == est)]
            if len(x) < 5:
                continue
            big = x[x["bias_bern"].abs() > 0.1]
            rows.append(dict(part="ii_iii_vs_bernoulli", des=des, est=est, cells=len(x), cells_bias_bern_gt_0p1=len(big),
                             share_bias_reduced_3se=float((big["abs_bias_reduction"] > 3 * big["abs_bias_reduction_se"]).mean()) if len(big) else np.nan,
                             median_rel_reduction=float(big["rel_reduction"].median()) if len(big) else np.nan,
                             share_rmse_improves=float((x["verdict"] == "improves").mean()), share_rmse_worse=float((x["verdict"] == "worse").mean()),
                             median_sd_ratio_to_bern=float(x["sd_ratio_to_bern"].median())))
    return pd.DataFrame(rows)

def h9_calib():
    """H9'(i) post hoc calibration (labelled post hoc): the declared criterion compares |measured - predicted| with 3 combined Monte Carlo SE.  Per cell and graph draw
    the discrepancy d = measured bias - projection bias (mean of the two Monte Carlo projection runs where there are two, else the one) is compared with its
    within-cell Monte Carlo SE (over assignments) and, by cell group, its spread over graph draws: sd(d) / rms(bias_se) > 1 means the within-cell SE leaves out a
    component that is constant over the assignments of one graph draw (the frozen noise of the outcomes).  Cells of grid C (sigma varies) show how d scales with sigma."""
    reps, gr, th, cfg = A.load("h9")
    m = A.est_metrics(reps, S_NORM)
    m = m[m["est"].isin(["L", "Q"])]
    tp = _theory_per_graph(th)
    thb = th[th["feature"].str.startswith("mcb:")].copy()
    thb["est"] = thb["feature"].str.split(":").str[1]
    m = m.merge(tp[["cell", "gi", "est", "bias_th_mc"]], on=["cell", "gi", "est"], how="left").merge(thb[["cell", "gi", "est", "bias"]].rename(columns={"bias": "bias_mcb"}), on=["cell", "gi", "est"], how="left")
    m["pred"] = m[["bias_th_mc", "bias_mcb"]].mean(1)
    m = m[m["pred"].notna()]
    m["d"] = m["bias"] - m["pred"]
    cf = _h9_design_cols(cfg)[["cell", "des", "rname", "sig", "width"]]
    m = m.merge(cf, on="cell", how="left")
    m["grid"] = m["cell"].str.split(".").str[1].str.extract(r"^(sbmn)")[0].fillna("AB")
    rows = []
    for (des, est, grid, sig), g in m.groupby(["des", "est", "grid", "sig"]):
        if len(g) < 6:
            continue
        rows.append(dict(des=des, est=est, grid=grid, sigma=sig, cells_x_draws=len(g), rms_bias_se=float(np.sqrt((g["bias_se"] ** 2).mean())), sd_d=float(g["d"].std(ddof=1)),
                         rms_d=float(np.sqrt((g["d"] ** 2).mean())), ratio_sd_d_to_se=float(g["d"].std(ddof=1) / np.sqrt((g["bias_se"] ** 2).mean())),
                         share_abs_d_le_3se=float((g["d"].abs() <= 3 * g["bias_se"]).mean()), share_abs_d_le_3sd_d=float((g["d"].abs() <= 3 * g["d"].std(ddof=1)).mean())))
    return pd.DataFrame(rows)


def h9_coverage():
    """H9'(iv): H7 interval coverage under Bernoulli(.5), narrow and wide cluster-level p (cells h9x.cov.*), with exposure support and curvature-rule columns."""
    cv = coverage("h9x", only="h9x.cov.")
    reps, gr, th, cfg = A.load("h9x")
    cfg = cfg[cfg["cell"].str.startswith("h9x.cov.")]
    reps = reps[reps["cell"].str.startswith("h9x.cov.")]
    cf = _h9_design_cols(cfg)[["cell", "graph", "rname", "sig", "des", "width", "tier"]].rename(columns={"graph": "graph_spec", "rname": "resp", "sig": "sigma"})
    ex = reps.groupby(["cell", "gi"]).agg(sd_g=("sd_g", "mean"), g_q01=("g_q01", "mean"), g_q99=("g_q99", "mean"), c2_sd=("c2", "std"), se_c2=("se_c2", "mean"),
                                           mhat=("mhat", "mean"), mhat_sd=("mhat", "std"), bound_mean=("bound_c", "mean")).reset_index()
    ex = ex.groupby("cell").mean(numeric_only=True).drop(columns="gi").reset_index()
    out = cv.drop(columns=[c for c in ("graph", "rname", "sig", "tier", "suite") if c in cv]).merge(cf, on="cell", how="left").merge(ex, on="cell", how="left")
    return out


# ---------------------------------------------------------------- optional (post hoc): does sandwich / Lambda track transitivity or neighbourhood overlap?

# ---------------------------------------------------------------- H9'' (Brief rev. 8): corner mass and cuttability
def h9z_cells():
    """H9'' held-out cells (suite h9z): same columns as h9_cells."""
    return h9_cells((("h9z", None),))


def _corner_load(suite):
    return pd.read_csv(os.path.join(OUT, f"corner_mass_{suite}.csv"))[["cell", "rho", "rho_se", "purity", "K", "max_cluster_share"]].rename(
        columns={"rho": "rho_corner", "K": "K_design"})


def _read_or(name, fn):
    f = os.path.join(OUT, name + ".csv")
    return pd.read_csv(f) if os.path.exists(f) else fn()


def _corner_effects_generic(d, key, se=True):
    """Every non-Bernoulli cell of `d` (cell x estimator table) against the Bernoulli cell with the same `key` columns: relative |bias| reduction, RMSE ratio, SD ratio."""
    b = d[d["design_type"] == "bern"].drop_duplicates(key + ["est"]).set_index(key + ["est"])
    rows = []
    for _, r in d[d["design_type"] != "bern"].iterrows():
        k = tuple(r[c] for c in key) + (r["est"],)
        if k not in b.index:
            continue
        o = b.loc[k]
        ab, ad = abs(o["bias"]), abs(r["bias"])
        rows.append(dict(cell=r["cell"], base=o["cell"], suite=r["suite"], graph=r["graph"], rname=r["rname"], sig=r["sig"], est=r["est"], des=r["design_type"], bias=r["bias"],
                         bias_bern=o["bias"], rel_reduction=(ab - ad) / ab if ab > 1e-9 else np.nan, sd_ratio_to_bern=r["sd"] / o["sd"], rmse_ratio=r["rmse"] / o["rmse"],
                         bias_se=r["bias_se"], bias_se_bern=o["bias_se"]))
    return pd.DataFrame(rows)


def corner_dev():
    """H9'' development sample: every non-Bernoulli cell of h9, h9y, gcr, gcr2 with its Bernoulli(.5) reference, with rho (corner mass), purity, K of the design (`corner_mass_<suite>.csv`)."""
    parts = []
    h9 = _read_or("h9_cells", h9_cells); h9 = h9[h9["suite"] == "h9"].copy()
    h9["grid"] = h9["cell"].str.split(".").str[1].str.startswith("sbmk")
    h9 = h9.rename(columns={"des": "design_type"}) if "design_type" not in h9 else h9
    for name, d, key in (("h9", h9, ["graph", "rname", "sig", "grid"]), ("h9y", _read_or("h9y_cells", h9y_cells), ["graph", "rname", "sig"]),
                         ("gcr", cells("gcr"), ["graph", "rname", "sig"]), ("gcr2", cells("gcr2"), ["graph", "rname", "sig"])):
        d = d[d["est"].isin(["L", "Q"])].copy()
        if "grid" not in d and "grid" in key:
            d["grid"] = False
        e = _corner_effects_generic(d.assign(suite=name), key)
        e = e.merge(_corner_load(name), on="cell", how="left")
        # H9': only where the Bernoulli |bias| exceeds .1 for the reduction (the rank statistics use `use_bias`)
        e["use_bias"] = e["bias_bern"].abs() > 0.1
        parts.append(e)
    return pd.concat(parts, ignore_index=True)


def _spear(x, y):
    from scipy.stats import spearmanr
    m = np.isfinite(x) & np.isfinite(y)
    return float(spearmanr(x[m], y[m])[0]) if m.sum() > 3 else np.nan


def corner_dev_summary():
    """H9'' (D1, D2): rank correlations on the development sample (declared in docs/analysis_plan.md)."""
    e = _read_or("corner_dev", corner_dev)
    rows = []
    for est in ["L", "Q"]:
        x = e[(e["est"] == est) & e["use_bias"]]
        rows.append(dict(part="D1_reduction_vs_rho", est=est, subset="pooled", cells=len(x), spearman=_spear(x["rho_corner"], x["rel_reduction"])))
        for s, g in x.groupby("suite"):
            rows.append(dict(part="D1_reduction_vs_rho", est=est, subset=f"suite {s}", cells=len(g), spearman=_spear(g["rho_corner"], g["rel_reduction"])))
        for dt, g in x.groupby("des"):
            rows.append(dict(part="D1_reduction_vs_rho", est=est, subset=f"design {dt}", cells=len(g), spearman=_spear(g["rho_corner"], g["rel_reduction"])))
        w = [(_spear(g["rho_corner"], g["rel_reduction"]), len(g)) for _, g in x.groupby(["graph", "rname", "sig", "suite"]) if len(g) >= 4]
        w = [a for a, _ in w if np.isfinite(a)]
        rows.append(dict(part="D1_reduction_vs_rho", est=est, subset="mean within (suite x graph x response x sigma) groups with >= 4 designs", cells=len(w), spearman=float(np.mean(w)) if w else np.nan))
    for est in ["L", "Q"]:
        x = e[(e["est"] == est)]
        for lab, col in (("purity", "purity"), ("K", "K_design"), ("rho", "rho_corner")):
            rows.append(dict(part=f"D2_rmse_ratio_vs_{lab}", est=est, subset="pooled", cells=int(x[col].notna().sum()), spearman=_spear(x[col], x["rmse_ratio"])))
            for dt, g in x.groupby("des"):
                rows.append(dict(part=f"D2_rmse_ratio_vs_{lab}", est=est, subset=f"design {dt}", cells=int(g[col].notna().sum()), spearman=_spear(g[col], g["rmse_ratio"])))
            for s, g in x.groupby("suite"):
                rows.append(dict(part=f"D2_rmse_ratio_vs_{lab}", est=est, subset=f"suite {s}", cells=int(g[col].notna().sum()), spearman=_spear(g[col], g["rmse_ratio"])))
    return pd.DataFrame(rows)



def h9z_effects():
    """H9'' held-out cells against Bernoulli(.5) (as h9_effects) with rho, purity, K of the design."""
    e = h9_effects("h9z_cells")
    return e.merge(_corner_load("h9z"), on="cell", how="left")


def h9z_gcr_by_graph():
    """GCR against Bernoulli(.5) per held-out graph (REG-L): clusters, purity, RMSE ratio, cells where GCR has the lowest RMSE of the four designs."""
    e = h9z_effects()
    e = e[e.est == "L"]
    low = e.loc[e.groupby(["graph", "rname", "sig"]).rmse.idxmin()]
    low = low[low.des == "gcr"].groupby("graph").size().rename("cells_gcr_lowest")
    g = e[e.des == "gcr"].groupby("graph").agg(K_design=("K_design", "median"), purity=("purity", "median"), rmse_ratio_min=("rmse_ratio", "min"),
                                              rmse_ratio_median=("rmse_ratio", "median"), rmse_ratio_max=("rmse_ratio", "max"), cells=("rmse_ratio", "size"))
    return g.join(low).fillna({"cells_gcr_lowest": 0}).astype({"cells_gcr_lowest": int}).reset_index()


H9Z_ORDER = ["bern", "cbern", "ctwo", "gcr"]      # declared order of rho: Bernoulli < uniform wide < two-point wide < GCR


def h9z_summary():
    """H9'' held-out criteria H1-H3 of docs/analysis_plan.md.  Rows: part, est, subset, counts / statistics."""
    c = _read_or("h9z_cells", h9z_cells)
    e = _read_or("h9z_effects", h9z_effects)
    cr = _corner_load("h9z")
    c = c.merge(cr, on="cell", how="left")
    c["graphn"] = c["cell"].str.split(".").str[1]
    e["graphn"] = e["cell"].str.split(".").str[1]
    rows = []
    for est in ["L", "Q"]:
        x = e[(e["est"] == est) & (e["bias_bern"].abs() > 0.1)]
        rows.append(dict(part="H1_pooled_spearman", est=est, subset="all graphs", n=len(x), value=_spear(x["rho_corner"], x["rel_reduction"])))
        for gname, g in x.groupby("graphn"):
            rows.append(dict(part="H1_pooled_spearman", est=est, subset=gname, n=len(g), value=_spear(g["rho_corner"], g["rel_reduction"])))
        for rn, g in x.groupby("rname"):
            rows.append(dict(part="H1_pooled_spearman", est=est, subset=f"response {rn}", n=len(g), value=_spear(g["rho_corner"], g["rel_reduction"])))
        # order of |bias| within each (graph, response, sigma) group: pairs by declared rho order, discordant = higher-rho design has larger |bias| by > 2 combined SE
        full, disc, pairs, groups = 0, 0, 0, 0
        for (gn, rn, sg), g in c[c["est"] == est].groupby(["graphn", "rname", "sig"]):
            g = g.set_index("des").reindex(H9Z_ORDER)
            if g["bias"].isna().any() or abs(g.loc["bern", "bias"]) <= 0.1:
                continue
            groups += 1
            bad = 0
            for i in range(4):
                for j in range(i + 1, 4):
                    pairs += 1
                    d = abs(g.iloc[j]["bias"]) - abs(g.iloc[i]["bias"])
                    if d > 2 * np.hypot(g.iloc[i]["bias_se"], g.iloc[j]["bias_se"]):
                        disc += 1; bad += 1
            full += bad == 0
        rows.append(dict(part="H1_order", est=est, subset="groups with |bias_Bern| > .1", n=groups, value=full / max(groups, 1), extra=f"full order {full}/{groups}; discordant pairs {disc}/{pairs}"))
    # H2: ER, three high-rho designs, REG-L: cells with RMSE below Bernoulli's by more than 2 SE
    er = e[(e["graphn"] == "er10") & (e["est"] == "L")]
    for sg, g in [("all", er)] + [(f"sigma {s}", er[er["sig"] == s]) for s in sorted(er["sig"].unique())]:
        rows.append(dict(part="H2_ER_rmse_improves", est="L", subset=sg, n=len(g), value=int((g["verdict"] == "improves").sum()), extra=f"worse {int((g['verdict'] == 'worse').sum())}"))
    for rn in sorted(er["rname"].unique()):
        g = er[er["rname"] == rn]
        rows.append(dict(part="H2_ER_rmse_improves", est="L", subset=f"response {rn}", n=len(g), value=int((g["verdict"] == "improves").sum()), extra=f"worse {int((g['verdict'] == 'worse').sum())}"))
    # H1: cluster bootstrap (over the (graph, response, sigma) groups) of the pooled Spearman, post hoc interval for the declared statistic
    rng = np.random.default_rng(1)
    for est in ["L", "Q"]:
        x = e[(e["est"] == est) & (e["bias_bern"].abs() > 0.1)].copy()
        x["grp"] = x["graphn"] + "." + x["rname"] + "." + x["sig"].astype(str)
        gl = {k: v for k, v in x.groupby("grp")}
        keys = list(gl)
        bs = []
        for _ in range(500):
            xb = pd.concat([gl[k] for k in rng.choice(keys, len(keys))])
            bs.append(_spear(xb["rho_corner"], xb["rel_reduction"]))
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        rows.append(dict(part="H1_pooled_spearman_ci", est=est, subset="all graphs (cluster bootstrap over groups)", n=len(keys), value=_spear(x["rho_corner"], x["rel_reduction"]),
                         extra=f"95% [{lo:.2f}, {hi:.2f}]"))
        # post hoc: Spearman within each response (the response sets the level of the reduction at equal rho)
    # H4: bias prediction (one 1000-draw MC run per cell; tolerance max(3 SE, 10% |pred|) without a prediction-error term) and s.e. ratios
    for est in ["L", "Q"]:
        xx = c[(c["est"] == est) & c["bias_pred"].notna()]
        for lab, g in [("all", xx)] + [(f"design {k}", v) for k, v in xx.groupby("des")]:
            sl = np.polyfit(g["bias_pred"], g["bias"], 1)[0]
            tol = np.maximum(3 * g["bias_se"], 0.1 * g["bias_pred"].abs())
            rows.append(dict(part="H4_bias_prediction", est=est, subset=lab, n=len(g), value=float(sl),
                             extra=f"R2 {np.corrcoef(g['bias_pred'], g['bias'])[0, 1] ** 2:.3f}; share within tol {float(((g['bias'] - g['bias_pred']).abs() <= tol).mean()):.3f}; median |diff| {float((g['bias'] - g['bias_pred']).abs().median()):.4f}"))
    sr = _read_or("h9z_se", lambda: h9y_se("h9z"))
    for k in ["iid_L", "hc_L", "cr_L", "boot_L", "cr_Q"]:
        for lab, g in [("all", sr)] + [(f"design {d_}", v) for d_, v in sr.groupby("des")]:
            rows.append(dict(part="H4_se_ratio", est=k, subset=lab, n=len(g), value=float(g[f"ratio_{k}"].median()), extra=f"min {g[f'ratio_{k}'].min():.2f} max {g[f'ratio_{k}'].max():.2f}"))
    # H3: GCR has the lowest RMSE of the four designs at sigma = .25 on ego and SBM r150
    for gn in ["ego", "sbmr150", "sbmr60", "sbmr20", "sbmk80r60", "er10"]:
        for sg in [0.25, 1.0]:
            hit, tot, det = 0, 0, []
            for rn in ["conc", "conv", "thresh"]:
                g = c[(c["graphn"] == gn) & (c["est"] == "L") & (c["rname"] == rn) & (c["sig"] == sg)].set_index("des")
                if len(g) < 4:
                    continue
                tot += 1
                best = g["rmse"].idxmin(); hit += best == "gcr"; det.append(f"{rn}:{best}")
            rows.append(dict(part="H3_gcr_lowest_rmse", est="L", subset=f"{gn} sigma {sg}", n=tot, value=hit, extra=" ".join(det)))
    # rank correlation of the RMSE ratio with purity / rho (descriptive, as D2)
    for est in ["L", "Q"]:
        x = e[e["est"] == est]
        for lab, col in (("purity", "purity"), ("K", "K_x" if "K_x" in x else "K"), ("rho", "rho_corner")):
            rows.append(dict(part=f"D2_rmse_ratio_vs_{lab}", est=est, subset="all held-out", n=int(x[col].notna().sum()), value=_spear(x[col], x["rmse_ratio"])))
    return pd.DataFrame(rows)


def graph_clustering(A_):
    """Global transitivity (3 x triangles / connected triples) and the mean edge-wise Jaccard overlap of the open neighbourhoods."""
    A_ = A_.tocsr()
    d = np.asarray(A_.sum(1)).ravel()
    C = (A_ @ A_).multiply(A_)                       # common-neighbour counts on the edges
    tri3 = C.sum()                                   # = 6 x triangles
    triples = (d * (d - 1)).sum() / 2
    trans = tri3 / 2 / triples
    r, c = A_.nonzero()
    cn = np.asarray(C[r, c]).ravel()
    jac = cn / (d[r] + d[c] - cn)
    return float(trans), float(jac.mean())


def overlap_posthoc():
    """Post hoc (Brief rev. 5, request item 3): per graph draw of the `collapse` suite, the ratio of the sandwich variance to the iid-leverage variance
    (V_sand / V_iid) against the graph's transitivity and mean neighbourhood Jaccard overlap (graphs regenerated from the cell seeds).  Summary rows:
    Spearman correlation across graph draws within each (p, response, noise) cell type (median over cell types) and pooled with cell-type
    fixed effects, for the synthetic families and the real graphs separately."""
    from scipy.stats import spearmanr
    from . import graphs
    d = collapse_cells("collapse")
    d = d[(d["sig"].astype(float) > 0)].copy()
    d["sand_over_iid"] = d["V_sand"] / d["V_iid"]
    st = {}
    for (gs, gi) in d[["graph", "gi"]].drop_duplicates().itertuples(index=False):
        st[(gs, gi)] = graph_clustering(graphs.make(gs, gi).A)
    d["transitivity"] = [st[(a, b)][0] for a, b in zip(d["graph"], d["gi"])]
    d["jaccard"] = [st[(a, b)][1] for a, b in zip(d["graph"], d["gi"])]
    d["ctype"] = d["design_p"].astype(str) + "|" + d["rname"] + "|" + d["sig"].astype(str)
    d["log_ratio"] = np.log(d["sand_over_iid"])
    units = d[["cell", "gi", "fam", "graph", "real", "design_p", "rname", "sig", "n", "dmean", "dharm", "transitivity", "jaccard", "V_sand", "V_iid", "sand_over_iid", "var_meas"]]
    rows = []
    for grp, g in (("synthetic", d[~d["real"]]), ("real", d[d["real"]]), ("all", d)):
        for stat in ("transitivity", "jaccard"):
            per = []
            for ct, x in g.groupby("ctype"):
                x = x.groupby(["graph", "gi"]).agg(lr=("log_ratio", "mean"), v=(stat, "mean"), dm=("dmean", "mean")).reset_index()
                if len(x) >= 6 and x["v"].std() > 0:
                    per.append(spearmanr(x["v"], x["lr"])[0])
            # pooled with cell-type fixed effects (demeaned within cell type), with and without controlling log mean degree
            y = g["log_ratio"] - g.groupby("ctype")["log_ratio"].transform("mean")
            v = g[stat] - g.groupby("ctype")[stat].transform("mean")
            ld = np.log(g["dmean"]); ld = ld - ld.groupby(g["ctype"]).transform("mean")
            b = np.polyfit(v, y, 1)[0] if v.std() > 0 else np.nan
            r2 = np.corrcoef(v, y)[0, 1] ** 2 if v.std() > 0 else np.nan
            X = np.c_[v, ld]; coef = np.linalg.lstsq(X, y, rcond=None)[0]
            res = y - X @ coef; r2_both = 1 - (res ** 2).sum() / (y ** 2).sum()
            r2_deg = np.corrcoef(ld, y)[0, 1] ** 2 if ld.std() > 0 else np.nan
            rows.append(dict(group=grp, statistic=stat, graph_draws=int(g[["graph", "gi"]].drop_duplicates().shape[0]), cell_types=int(g["ctype"].nunique()),
                             spearman_median=float(np.median(per)) if per else np.nan, spearman_min=float(np.min(per)) if per else np.nan,
                             spearman_max=float(np.max(per)) if per else np.nan, slope_fe=b, r2_fe=r2, r2_fe_stat_and_logdegree=r2_both, r2_fe_logdegree_only=r2_deg))
    out = pd.DataFrame(rows)
    out.insert(0, "table", "summary")
    units.insert(0, "table", "unit")
    return pd.concat([out, units], ignore_index=True)


TABLES = {f"spine_{s}": (lambda s=s: spine(s)) for s in ["spineN", "spineD", "spineP", "spineK"]}
TABLES |= {"tangent_summary": tangent_summary}
TABLES |= {"h9_cells": h9_cells, "h9_effects": h9_effects, "h9_summary": h9_summary, "h9_coverage": h9_coverage, "h9y_cells": h9y_cells, "h9y_effects": lambda: h9_effects("h9y_cells"), "h9y_se": h9y_se, "h9_biasse": h9_biasse, "h9_calib": h9_calib}
TABLES |= {"overlap_posthoc": overlap_posthoc}
TABLES |= {"h9z_effects": h9z_effects, "h9z_summary": h9z_summary, "h9z_se": lambda: h9y_se("h9z"), "h9z_cells": h9z_cells, "corner_dev": corner_dev, "corner_dev_summary": corner_dev_summary, "h9z_gcr_by_graph": h9z_gcr_by_graph}
TABLES |= {"h3_heldout": h3_heldout, "h3_summary": h3_summary, "h3_regime": h3_regime, "h3_practical": h3_practical, "h3_hajek_var": h3_hajek_var, "h3_rprime": h3_rprime, "pstar_pred": pstar_pred, "pstar": pstar, "variance_se": variance_se, "variance_se_summary": variance_se_summary}
TABLES |= {"coverage": coverage, "gcr_summary": gcr_summary, "stress_summary": stress_summary}
POOLED = {"learners": "learners+learners2"}                  # deviation 12: learners pooled with its top-up (R = 200 per cell)
TABLES |= {f"cells_{x}": (lambda x=x: cells(POOLED.get(x, x))) for x in ["collapse", "gcr", "tangent", "stress", "cross", "learners"]}
TABLES |= {f"h3_{x}": (lambda x=x: paired(POOLED.get(x, x))) for x in ["collapse", "gcr", "tangent", "stress", "cross", "learners"]}
TABLES |= {"collapse_cells": collapse_cells, "collapse_summary": collapse_summary}
TABLES |= {"diag_units": diag_units, "diag_eval": diag_eval, "diag_failures": diag_failures, "diag_posthoc": diag_posthoc}
TABLES |= {f"h3_{s}": (lambda s=s: paired(s)) for s in ["spineN", "spineD", "spineP", "spineK"]}


def main(names):
    os.makedirs(OUT, exist_ok=True)
    if names == ["all"]:
        names = list(TABLES)
    for n in names:
        df = TABLES[n]()
        df.to_csv(os.path.join(OUT, f"{n}.csv"), index=False, float_format="%.6g")
        print(n, df.shape)


if __name__ == "__main__":
    main(sys.argv[1:] or ["all"])
