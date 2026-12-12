"""Summaries for H1-H6, real graphs. Usage: python3 scripts/analyze.py [h1 h1het h3 h4 h2 h6 real h5]. Writes results/summary/*.csv and prints."""
import sys, glob, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from scipy import stats
sys.path.insert(0, "code")
rng = np.random.default_rng(0)
OUT = "results/summary/"

def load(exp):
    fs = sorted(glob.glob(f"results/raw/{exp}/*.csv.gz"))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()

def graph_level(df, col, truth="truth"):
    """mean error per graph draw (the graph-draw layer is the unit for the bias SE)."""
    e = (df[col] - df[truth]); return e.groupby(df["gi"]).mean()

def bias_se(df, col):
    gl = graph_level(df, col).dropna(); e = (df[col] - df.truth).dropna()
    if len(gl) >= 4: return gl.mean(), gl.std(ddof=1) / np.sqrt(len(gl))
    return e.mean(), e.std(ddof=1) / np.sqrt(len(e))

def rmse_ci(err, B=300):
    err = np.asarray(err, float); err = err[~np.isnan(err)]
    bs = [np.sqrt(np.mean(rng.choice(err, len(err)) ** 2)) for _ in range(B)]
    return np.sqrt(np.mean(err ** 2)), np.percentile(bs, 2.5), np.percentile(bs, 97.5)

def cover(df, col, se):
    ok = (df[col] - df.truth).abs() <= 1.96 * df[se]; return ok[df[se].notna() & df[col].notna()].mean()

# ----------------------------------------------------------------------------- H1
def h1():
    d = load("h1"); rows = []
    for cell, c in d.groupby("cell"):
        err = c.ols_frac - c.truth; n, p = c.n.iloc[0], float(c.p.iloc[0]) if "p" in c else None
        p = float(c["p"].iloc[0]); dbar = c.dbar.mean()
        pred = np.sqrt((1 + dbar) / (n * p * (1 - p))); r, lo, hi = rmse_ci(err)
        rows.append(dict(cell=cell, n=n, d_nominal=int(c.fam.iloc[0] == "reg") * int(cell.split("_d")[1].split("_")[0]), dbar=dbar, p=p, rmse=r, rmse_lo=lo, rmse_hi=hi,
                         pred=pred, ratio=r / pred, ratio_lo=lo / pred, ratio_hi=hi / pred, bias=err.mean(), bias_se=err.std() / np.sqrt(len(err)),
                         exact_pred=c.lev.mean(), ratio_exact=r / c.lev.mean(), hc1_se_mean=c.se_hc.mean()))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h1_cells.csv", index=False)
    inb = t.ratio.between(0.9, 1.1)
    print(f"H1: {len(t)} cells; ratio measured/formula min {t.ratio.min():.3f} median {t.ratio.median():.3f} max {t.ratio.max():.3f}; in [0.9,1.1]: {inb.sum()}/{len(t)}; CI-contained-in-[0.9,1.1]: {((t.ratio_lo>=.9)&(t.ratio_hi<=1.1)).sum()}")
    print("  ratio by d_nominal:", t.groupby("d_nominal").ratio.agg(["min", "median", "max"]).round(3).to_dict("index"))
    print("  ratio by p:", t.groupby("p").ratio.median().round(3).to_dict(), " by n:", t.groupby("n").ratio.median().round(3).to_dict())
    print(f"  max |bias|/se: {(t.bias/t.bias_se).abs().max():.2f}; min,max ratio_exact {t.ratio_exact.min():.3f},{t.ratio_exact.max():.3f}")
    # slopes (log-log) with CI: vs n at fixed (d,p); vs d (d>=20) at fixed (n,p)
    sl = []
    for (d_, p_), g in t.groupby(["d_nominal", "p"]):
        r = stats.linregress(np.log(g.n), np.log(g.rmse)); sl.append(dict(kind="n", d=d_, p=p_, slope=r.slope, se=r.stderr))
    for (n_, p_), g in t[t.d_nominal >= 20].groupby(["n", "p"]):
        r = stats.linregress(np.log(g.dbar + 1), np.log(g.rmse)); sl.append(dict(kind="d", n=n_, p=p_, slope=r.slope, se=r.stderr))
    sl = pd.DataFrame(sl); sl.to_csv(OUT + "h1_slopes.csv", index=False)
    for k in "nd":
        s = sl[sl.kind == k]; print(f"  slope vs {k}: mean {s.slope.mean():+.3f} (range {s.slope.min():+.3f}..{s.slope.max():+.3f}); expected {'-0.5' if k=='n' else '+0.5 (for d>>1)'}")
    pooled = stats.linregress(np.log(t.n), np.log(t.rmse / np.sqrt(((1 + t.dbar) / (t.p * (1 - t.p)))))); print(f"  pooled slope of log(rmse/sqrt((1+d)/(p(1-p)))) on log n: {pooled.slope:+.4f} +- {1.96*pooled.stderr:.4f}")
    return t

def h1het():
    d = load("h1het")
    if d.empty: return
    rows = []
    for cell, c in d.groupby("cell"):
        for e in ["ols_frac", "ols_deg"]:
            err = c[e] - c.truth; r, lo, hi = rmse_ci(err); pred = np.sqrt((1 + c.dbar.mean()) / (c.n.iloc[0] * .25))
            rows.append(dict(cell=cell, est=e, d=c.d.iloc[0], sigma_w=c.sigma_w.iloc[0], a_comm=float(cell.split("_ac")[1]), dbar=c.dbar.mean(), rmse=r, ratio=r / pred, ratio_lo=lo / pred, ratio_hi=hi / pred,
                             bias=bias_se(c, e)[0], bias_se=bias_se(c, e)[1], cov_hc=cover(c, e, "se_hc") if e == "ols_frac" else np.nan, hc_over_rmse=c.se_hc.mean() / r if e == "ols_frac" else np.nan))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h1het_cells.csv", index=False)
    print("H1het (ratio RMSE / (1+dbar) formula, ols_frac):\n", t[t.est == "ols_frac"].groupby(["sigma_w", "a_comm"]).agg(ratio=("ratio", "median"), lo=("ratio", "min"), hi=("ratio", "max"), cov_hc=("cov_hc", "mean")).round(3))

# ----------------------------------------------------------------------------- H3
def h3():
    d = load("h3"); rows = []
    for cell, c in d.groupby("cell"):
        pb = (c.groupby("gi").proj_tau.first() - c.groupby("gi").truth.first()).mean()
        for e in ["ols_frac", "ols_cnt", "ols_deg", "ols_quad", "oracle", "dim"]:
            b, se = bias_se(c, e); rows.append(dict(cell=cell, mech=c.mech.iloc[0], p=float(c.p.iloc[0]), design=c.kind.iloc[0], regime=c.regime.iloc[0], est=e, bias=b, bias_se=se,
                                                    proj_bias=pb if e == "ols_frac" else np.nan, rmse=rmse_ci((c[e] - c.truth), 1)[0], cov_hc=cover(c, e, "se_hc") if e == "ols_frac" else np.nan,
                                                    cov_ub=cover(c, e, "se_ub") if e == "ols_frac" else np.nan, cov_cb=cover(c, e, "se_cb") if e == "ols_frac" else np.nan,
                                                    gap_dist=c.gap_dist.mean(), gap_share=c.gap_share.mean(), cond=c.cond.median(), cut=c.cut.mean()))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h3_cells.csv", index=False)
    o = t[t.est == "ols_frac"].copy(); reg = []
    for key, g in [("all", o)] + [(k, g) for k, g in o.groupby("design")] + [(k, g) for k, g in o.groupby("regime")]:
        r = stats.linregress(g.proj_bias, g.bias); ci = 1.96 * r.stderr
        reg.append(dict(subset=key, ncell=len(g), slope=r.slope, slope_lo=r.slope - ci, slope_hi=r.slope + ci, intercept=r.intercept, r2=r.rvalue ** 2,
                        max_abs_dev=(g.bias - g.proj_bias).abs().max(), cells_within_3se=((g.bias - g.proj_bias).abs() <= 3 * g.bias_se + 0.01).mean()))
    reg = pd.DataFrame(reg); reg.to_csv(OUT + "h3_regression.csv", index=False); print("H3 regression of measured on projection bias (ols_frac):\n", reg.round(3).to_string())
    q = o[(o.mech == "quad") & (o.design == "bern") & (o.regime == "model")].sort_values("p")
    print("  quad mech, Bernoulli, model-based: p, measured bias, proj:\n", q[["p", "bias", "bias_se", "proj_bias"]].round(3).to_string(index=False))
    return t

def h3n():
    d = load("h3n")
    if d.empty: return
    rows = []
    for cell, c in d.groupby("cell"):
        for e in ["ols_frac", "oracle"]:
            b, se = bias_se(c, e); rows.append(dict(cell=cell, n=c.n.iloc[0], mech=c.mech.iloc[0], p=float(c.p.iloc[0]), est=e, bias=b, bias_se=se, rmse=rmse_ci(c[e] - c.truth, 1)[0], sd=(c[e] - c.truth).std()))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h3n_cells.csv", index=False)
    print("H3n (bias vs n):\n", t[t.est == "ols_frac"].pivot_table(index=["mech", "p"], columns="n", values="bias").round(3).to_string())

# ----------------------------------------------------------------------------- H4
def h4():
    d = load("h4"); rows = []
    for cell, c in d.groupby("cell"):
        eb, _ = bias_se(c.assign(_e=c.edge_pred_bias + c.truth), "_e")
        for e in ["ols_frac", "ols_quad", "oracle", "lasso", "gbm"]:
            b, se = bias_se(c, e); rows.append(dict(cell=cell, mech=c.mech.iloc[0], p=float(c.p.iloc[0]), design=c.kind.iloc[0], est=e, bias=b, bias_se=se, rmse=rmse_ci(c[e] - c.truth, 1)[0],
                                                    edge_pred=c.edge_pred_bias.mean(), gap_dist=c.gap_dist.mean(), lasso_k=c.lasso_k.mean() if e == "lasso" else np.nan))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h4_cells.csv", index=False)
    g = t[t.est == "gbm"].copy(); g["dec"] = (g.bias.abs() > 2 * g.bias_se)
    for des, s in g.groupby("design"):
        s2 = s[s.dec]; ok = (np.sign(s2.bias) == np.sign(s2.edge_pred)) & ((s2.bias - s2.edge_pred).abs() <= 0.25 * s2.bias.abs())
        print(f"H4 gbm {des}: {len(s2)}/{len(s)} cells with |bias|>2SE; edge prediction right in sign and within 25%: {ok.sum()}/{len(s2)}; corr(measured, edge_pred)={np.corrcoef(s.bias, s.edge_pred)[0,1]:.3f}; median |bias| {s.bias.abs().median():.3f}")
    print(t.pivot_table(index=["mech", "design"], columns="est", values="bias", aggfunc="mean").round(3).to_string())
    return t

# ----------------------------------------------------------------------------- H2
def ratio_ci(a, b, B=300):
    a = np.asarray(a, float); b = np.asarray(b, float); a = a[~np.isnan(a)]; b = b[~np.isnan(b)]
    f = lambda x, y: np.sqrt(np.mean(x ** 2)) / np.sqrt(np.mean(y ** 2))
    bs = [f(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(B)]
    return f(a, b), np.percentile(bs, 2.5), np.percentile(bs, 97.5)

def h2():
    d = load("h2"); d["kc"] = d.cell.str.extract(r"gcr(\d+)$")[0]; rows = []
    for (mix, mech), g in d.groupby(["mix", "mech"]):
        bern = g[g.kind == "bern"]; comp = g[g.kind == "complete"]
        for est in ["ols_frac", "ols_deg", "oracle", "hajek_full", "dim"]:
            if est not in g: continue
            eb = (bern[est] - bern.truth).values
            for cell, c in g.groupby("cell"):
                if c.kind.iloc[0] == "bern": continue
                ec = (c[est] - c.truth).values; r, lo, hi = ratio_ci(ec, eb) if np.isfinite(ec).sum() > 20 and np.isfinite(eb).sum() > 20 else (np.nan,) * 3
                rows.append(dict(mix=mix, mech=mech, est=est, design=c.kind.iloc[0], kc=c.kc.iloc[0], ratio_vs_bern=r, lo=lo, hi=hi, rmse=np.sqrt(np.nanmean(ec ** 2)), rmse_bern=np.sqrt(np.nanmean(eb ** 2)),
                                 bias=np.nanmean(ec), bias_bern=np.nanmean(eb), cut=c.cut.mean(), cond=c.cond.median(), n_valid=int(np.isfinite(ec).sum()), ess=c.ess_full.median() if est == "hajek_full" else np.nan))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h2_cells.csv", index=False)
    for mech in ["linear", "mild_convex"]:
        print(f"H2 RMSE ratio (design / Bernoulli), ols_frac, {mech}:\n", t[(t.est == "ols_frac") & (t.mech == mech)].assign(k=lambda x: x.design + x.kc.fillna("")).pivot_table(index="mix", columns="k", values="ratio_vs_bern").round(2).to_string())
    return t

def h2r():
    """H2 with Louvain-recovered clusters: RMSE / Bernoulli RMSE and bias, next to the planted 50-block GCR of h2."""
    r = load("h2r"); h = load("h2")
    if r.empty: return
    rows = []
    for (mix, mech), g in r.groupby(["mix", "mech"]):
        hb = h[(h.mix == mix) & (h.mech == mech)]
        for est in ["ols_frac", "oracle"]:
            eb = (hb[hb.kind == "bern"][est] - hb[hb.kind == "bern"].truth).values
            pl = hb[hb.cell.str.endswith("gcr50")]; ep = (pl[est] - pl.truth).values
            for kind, c in g.groupby("kind"):
                ec = (c[est] - c.truth).values; q, lo, hi = ratio_ci(ec, eb)
                rows.append(dict(mix=mix, mech=mech, est=est, design=kind, nc_mean=c.nc.mean(), cut=c.cut.mean(), rmse=np.sqrt(np.mean(ec ** 2)), ratio_vs_bern=q, lo=lo, hi=hi,
                                 bias=ec.mean(), rmse_planted50=np.sqrt(np.mean(ep ** 2)) if kind == "gcr" else np.nan, cut_planted50=pl.cut.mean() if kind == "gcr" else np.nan, rows=len(c)))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h2r_cells.csv", index=False)
    print("H2 recovered (Louvain) clusters, ols_frac, plain GCR: RMSE ratio vs Bernoulli, with planted-50 RMSE for reference\n",
          t[(t.est == "ols_frac") & (t.design == "gcr")][["mix", "mech", "nc_mean", "cut", "cut_planted50", "ratio_vs_bern", "rmse", "rmse_planted50", "bias"]].round(3).to_string(index=False))
    return t

# ----------------------------------------------------------------------------- H6
def h6():
    d = load("h6"); rows = []
    for (mech, p), g in d.groupby(["mech", g_p := d.p.astype(float)]) if False else d.groupby(["mech", "p"]):
        bern = g[g.kind == "bern"]
        for est in ["ols_frac", "ols_quad", "oracle", "lasso"]:
            eb = (bern[est] - bern.truth).values
            for cell, c in g.groupby("cell"):
                kind = c.kind.iloc[0]; ec = (c[est] - c.truth).values
                b, se = bias_se(c, est); r, lo, hi = ratio_ci(ec, eb)
                rows.append(dict(mech=mech, p=float(p), est=est, design=kind, kc=cell.split(kind)[-1] if kind != "bern" else "", bias=b, bias_se=se, rmse=np.sqrt(np.nanmean(ec ** 2)), rmse_ratio_vs_bern=r, lo=lo, hi=hi,
                                 gap_dist=c.gap_dist.mean(), gap_share=c.gap_share.mean(), cond=c.cond.median(), cut=c.cut.mean()))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h6_cells.csv", index=False)
    for est in ["ols_frac", "lasso"]:
        print(f"H6 {est}: |bias| and RMSE by design (mean over cells)\n", t[t.est == est].assign(ab=lambda x: x.bias.abs()).groupby(["mech", "design", "kc"]).agg(abs_bias=("ab", "mean"), rmse=("rmse", "mean"), gap=("gap_dist", "mean")).round(3).to_string())
    return t

# ----------------------------------------------------------------------------- real
def real():
    d = load("real"); rows = []
    for cell, c in d.groupby("cell"):
        base = dict(cell=cell, graph=c.fam.iloc[0], mech=c.mech.iloc[0], p=float(c.p.iloc[0]), design=c.kind.iloc[0], n=c.n.iloc[0], dbar=c.dbar.iloc[0], nc=c.nc.iloc[0], cut=c.cut.iloc[0], gap_dist=c.gap_dist.mean(), gap_share=c.gap_share.mean(), cond=c.cond.median(), R=len(c))
        for e in ["ols_frac", "ols_deg", "ols_quad", "oracle", "dim", "hajek_full", "hajek_thr", "lasso", "gbm"]:
            err = (c[e] - c.truth).dropna()
            rows.append(dict(base, est=e, truth=c.truth.iloc[0], bias=err.mean() if len(err) else np.nan, bias_se=err.std() / np.sqrt(len(err)) if len(err) > 1 else np.nan, sd=err.std(), rmse=np.sqrt((err ** 2).mean()) if len(err) else np.nan,
                             n_valid=len(err), cov_hc=cover(c, e, "se_hc") if e == "ols_frac" else np.nan, cov_ub=cover(c, e, "se_ub") if e == "ols_frac" else np.nan, cov_cb=cover(c, e, "se_cb") if e == "ols_frac" else np.nan,
                             proj_bias=c.proj_tau.iloc[0] - c.truth.iloc[0] if e == "ols_frac" else np.nan, edge_pred=c.edge_pred_bias.mean() if e == "gbm" else np.nan,
                             ess=c.ess_full.median() if e == "hajek_full" else (c.ess_thr.median() if e == "hajek_thr" else np.nan)))
    t = pd.DataFrame(rows); t.to_csv(OUT + "real_cells.csv", index=False)
    print("REAL: bias of ols_frac / gbm / oracle by graph, design, mech (mean over p)\n", t[t.est.isin(["ols_frac", "oracle", "gbm", "lasso"])].pivot_table(index=["graph", "design", "mech"], columns="est", values="bias").round(3).to_string())
    return t

# ----------------------------------------------------------------------------- H5
FEATS = {"A_trivial": ["log_n", "log_d", "p"], "B_+sandwich": ["log_n", "log_d", "p", "log_se_hc"],
         "C_+gap,lev": ["log_n", "log_d", "p", "log_se_hc", "gap_dist", "gap_share", "log_lev", "log_cond"],
         "D_+extrap-check": ["log_n", "log_d", "p", "log_se_hc", "gap_dist", "gap_share", "log_lev", "log_cond", "abs_ev_t", "abs_curv_t", "abs_dq_z"]}

def h5_prep():
    d = load("t2"); d = d.dropna(subset=["ols_frac", "se_hc"]).copy()
    d["err"] = d.ols_frac - d.truth
    d["abs_ev_t"] = d.ev_t.abs(); d["abs_curv_t"] = d.curv_t.abs(); d["abs_dq_z"] = (d.delta_quad / d.se_quad).abs()
    d["cov_hc"] = d.err.abs() <= 1.96 * d.se_hc; d["cov_ub"] = d.err.abs() <= 1.96 * d.se_ub; d["cov_cb"] = (d.err.abs() <= 1.96 * d.se_cb).where(d.se_cb.notna())
    d["log_n"] = np.log(d.n); d["log_d"] = np.log(d.dbar); d["log_se_hc"] = np.log(d.se_hc); d["log_lev"] = np.log(d.lev); d["log_cond"] = np.log10(d.cond.clip(upper=1e12))
    cols = sorted({c for v in FEATS.values() for c in v}); d[cols] = d[cols].replace([np.inf, -np.inf], np.nan); d = d.dropna(subset=cols + ["err"]).copy()
    d["split"] = np.where(d.fam.isin(["stanford3", "ego"]), "real", np.where(d.fam == "ws", "heldout_ws", "train"))
    return d

def auc(y, s):
    y = np.asarray(y); s = np.asarray(s)
    if y.min() == y.max(): return np.nan
    r = stats.rankdata(s); n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

def fit_pred(tr, te, cols, y, kind="lin"):
    from sklearn.linear_model import LinearRegression, LogisticRegression
    from sklearn.preprocessing import StandardScaler
    sc = StandardScaler().fit(tr[cols]); Xtr, Xte = sc.transform(tr[cols]), sc.transform(te[cols])
    if kind == "lin": m = LinearRegression().fit(Xtr, tr[y]); return m.predict(Xte)
    m = LogisticRegression(C=10, max_iter=2000).fit(Xtr, tr[y]); return m.decision_function(Xte)

def h5(B=500):
    d = h5_prep()
    # ---- setting level: aggregate replications; target log RMSE of the Chin OLS GATE error, and |bias| > thr
    agg = d.groupby("cell").agg(split=("split", "first"), fam=("fam", "first"), design=("design", "first"), n=("n", "mean"), dbar=("dbar", "mean"), p=("p", "first"),
                                rmse=("err", lambda e: np.sqrt((e ** 2).mean())), bias=("err", "mean"), proj=("proj_tau", "mean"), truth=("truth", "mean"),
                                se_hc=("se_hc", "mean"), lev=("lev", "mean"), cond=("cond", "median"), gap_dist=("gap_dist", "mean"), gap_share=("gap_share", "mean"),
                                abs_ev_t=("abs_ev_t", "mean"), abs_curv_t=("abs_curv_t", "mean"), abs_dq_z=("abs_dq_z", "mean"), nrep=("err", "size"), cov_hc=("cov_hc", "mean"))
    agg["log_rmse"] = np.log(agg.rmse); agg["log_n"] = np.log(agg.n); agg["log_d"] = np.log(agg.dbar); agg["log_se_hc"] = np.log(agg.se_hc); agg["log_lev"] = np.log(agg.lev); agg["log_cond"] = np.log10(agg.cond.clip(upper=1e12))
    agg["abs_bias"] = agg.bias.abs()
    agg.to_csv(OUT + "h5_settings.csv")
    tr = agg[agg.split == "train"]; res = []
    for test_name in ["heldout_ws", "real"]:
        te = agg[agg.split == test_name]
        for thr in (0.05, 0.10):
            tr = tr.assign(big=(tr.abs_bias > thr).astype(int)); te = te.assign(big=(te.abs_bias > thr).astype(int))
            for name, cols in FEATS.items():
                pr = fit_pred(tr, te, cols, "log_rmse"); r2 = 1 - ((te.log_rmse - pr) ** 2).sum() / ((te.log_rmse - te.log_rmse.mean()) ** 2).sum()
                a = auc(te.big, fit_pred(tr, te, cols, "big", "logit")) if tr.big.nunique() > 1 and te.big.nunique() > 1 else np.nan
                res.append(dict(test=test_name, thr=thr, n_test=len(te), frac_big_test=te.big.mean(), frac_big_train=tr.big.mean(), features=name, heldout_R2_logRMSE=r2, AUC_bias_gt_thr=a))
    r = pd.DataFrame(res)
    # bootstrap CI for increments (resample test settings, refit not repeated)
    inc = []
    for test_name in ["heldout_ws", "real"]:
        te = agg[agg.split == test_name]; trn = agg[agg.split == "train"]
        preds = {k: fit_pred(trn, te, c, "log_rmse") for k, c in FEATS.items()}
        for a, b in [("A_trivial", "B_+sandwich"), ("B_+sandwich", "C_+gap,lev"), ("B_+sandwich", "D_+extrap-check"), ("A_trivial", "D_+extrap-check")]:
            dif = []
            for _ in range(B):
                ix = rng.integers(0, len(te), len(te)); y = te.log_rmse.values[ix]; den = ((y - y.mean()) ** 2).sum()
                dif.append(((y - preds[a][ix]) ** 2).sum() / den - ((y - preds[b][ix]) ** 2).sum() / den)
            inc.append(dict(test=test_name, from_=a, to=b, dR2=np.mean(dif), lo=np.percentile(dif, 2.5), hi=np.percentile(dif, 97.5)))
    inc = pd.DataFrame(inc); r.to_csv(OUT + "h5_setting_level.csv", index=False); inc.to_csv(OUT + "h5_increments.csv", index=False)
    print("H5 setting level (train = dcsbm+ba; test = ws held-out, real graphs):\n", r.round(3).to_string(), "\n increments in held-out R2 (bootstrap over test settings):\n", inc.round(3).to_string())
    # ---- replication level: does the diagnostic computed from one experiment predict whether its interval covers / error large?
    rr = []
    trd = d[d.split == "train"].assign(miss=lambda x: (~x.cov_hc).astype(int), bigerr=lambda x: (x.err.abs() > 0.1).astype(int))
    rep_feats = {"A_trivial": ["log_n", "log_d", "p"], "B_+sandwich": ["log_n", "log_d", "p", "log_se_hc"], "C_+gap,lev": FEATS["C_+gap,lev"], "D_+extrap-check": FEATS["D_+extrap-check"]}
    for test_name in ["heldout_ws", "real"]:
        te = d[d.split == test_name].assign(miss=lambda x: (~x.cov_hc).astype(int), bigerr=lambda x: (x.err.abs() > 0.1).astype(int))
        for target in ["miss", "bigerr"]:
            for name, cols in rep_feats.items():
                rr.append(dict(test=test_name, target=target, base_rate=te[target].mean(), features=name, AUC=auc(te[target], fit_pred(trd, te, cols, target, "logit"))))
    rr = pd.DataFrame(rr); rr.to_csv(OUT + "h5_replication_level.csv", index=False); print("H5 replication level AUC (predict miss of HC1 interval / |err|>0.1):\n", rr.round(3).to_string())
    # ---- conditional coverage by flag
    flags = {"curv_test(|t|>2)": d.abs_curv_t > 2, "extrap_val(|t|>2)": d.abs_ev_t > 2, "delta_quad(|z|>2)": d.abs_dq_z > 2, "support(gap_dist>0.1)": d.gap_dist > 0.1}
    flags["any_check(curv|ev|dq)"] = flags["curv_test(|t|>2)"] | flags["extrap_val(|t|>2)"] | flags["delta_quad(|z|>2)"]
    rows = []
    for fn, fl in flags.items():
        for sp_ in ["train", "heldout_ws", "real", "all"]:
            m = np.ones(len(d), bool) if sp_ == "all" else (d.split == sp_).values
            for lab, sel in (("flagged_unsafe", fl.values & m), ("flagged_safe", (~fl.values) & m)):
                if sel.sum() == 0: continue
                s = d[sel]; rows.append(dict(flag=fn, split=sp_, group=lab, n_rep=len(s), share=sel.sum() / m.sum(), cov_hc=s.cov_hc.mean(), cov_ub=s.cov_ub.mean(), cov_cb=s.cov_cb.mean(),
                                            mean_abs_err=s.err.abs().mean(), median_se_hc=s.se_hc.median(), cov_hc_by_setting_mean=s.groupby("cell").cov_hc.mean().mean()))
    cc = pd.DataFrame(rows); cc.to_csv(OUT + "h5_conditional_coverage.csv", index=False)
    print("H5 conditional coverage (nominal 0.95):\n", cc.round(3).to_string())
    # coverage decomposition: which departure from the sandwich's assumptions drives under-coverage
    d2 = d.merge(agg[["abs_bias"]].rename(columns={"abs_bias": "set_abs_bias"}), left_on="cell", right_index=True)
    d2["a_comm_hi"] = np.where(d2.fam.isin(["dcsbm"]), d2.a_comm > 0.3, np.nan)
    d2["bias_small"] = d2.set_abs_bias < 0.05
    dec = d2.groupby(["fam", "bias_small"]).agg(n_rep=("err", "size"), cov_hc=("cov_hc", "mean"), cov_ub=("cov_ub", "mean"), cov_cb=("cov_cb", "mean")).reset_index()
    dec2 = d2[d2.fam == "dcsbm"].groupby(["a_comm_hi", "bias_small"]).agg(n_rep=("err", "size"), cov_hc=("cov_hc", "mean"), cov_ub=("cov_ub", "mean"), cov_cb=("cov_cb", "mean")).reset_index()
    dec3 = d2.groupby(["design", "bias_small"]).agg(n_rep=("err", "size"), cov_hc=("cov_hc", "mean"), cov_cb=("cov_cb", "mean")).reset_index()
    pd.concat([dec.assign(by="fam"), dec2.assign(by="dcsbm_a_comm_hi"), dec3.assign(by="design")]).to_csv(OUT + "h5_coverage_decomposition.csv", index=False)
    print("coverage decomposition (bias_small = setting |bias|<0.05):\n", dec.round(3).to_string(), "\n", dec2.round(3).to_string(), "\n", dec3.round(3).to_string())
    print("overall coverage:", {c: round(d[c].mean(), 3) for c in ["cov_hc", "cov_ub", "cov_cb"]}, "by split:\n", d.groupby("split")[["cov_hc", "cov_ub", "cov_cb"]].mean().round(3).to_string())
    return agg

if __name__ == "__main__":
    todo = sys.argv[1:] or ["h1", "h1het", "h3", "h3n", "h4", "h2", "h2r", "h6", "real", "h5"]
    for k in todo:
        print(f"\n===== {k} =====", flush=True); globals()[k]()
