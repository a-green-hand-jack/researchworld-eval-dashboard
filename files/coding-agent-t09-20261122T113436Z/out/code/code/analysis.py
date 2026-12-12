"""Build all figures, tables and number macros of the paper from results/summary.csv, results/theory_check.csv,
results/proj_bias.csv and (optional) results/summary_extra.csv.   usage: python analysis.py
Outputs: figs/*.pdf, paper/tables/*.tex, paper/numbers.tex, results/report.txt"""
import os, sys, json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter

ROOT = os.environ.get("GATE_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
RES = f"{ROOT}/results"; FIG = f"{ROOT}/figs"; TAB = f"{ROOT}/paper/tables"
os.makedirs(FIG, exist_ok=True); os.makedirs(TAB, exist_ok=True)
rd = lambda f: pd.read_csv(f"{RES}/{f}", keep_default_na=False, na_values=["nan", ""])
S = rd("summary.csv"); T = rd("theory_check.csv")
SX = rd("summary_extra.csv") if os.path.exists(f"{RES}/summary_extra.csv") else None
SA = rd("summary_align.csv") if os.path.exists(f"{RES}/summary_align.csv") else None
M = {}; REPORT = []


def say(*a):
    REPORT.append(" ".join(str(x) for x in a)); print(*a)


_DIG = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}
_REN = {"RelD100N16k": "RelDHundredNSixteenk", "RelD100N1k": "RelDHundredNOnek", "RelD20N16k": "RelDTwentyNSixteenk", "RelD20N1k": "RelDTwentyNOnek",
        "RelClD100N16k": "RelClDHundredNSixteenk", "RelClD20N16k": "RelClDTwentyNSixteenk", "ThBiasD20Min": "ThBiasDTwentyMin", "ThBiasD20Max": "ThBiasDTwentyMax",
        "ThBiasD100Min": "ThBiasDHundredMin", "ThBiasD100Max": "ThBiasDHundredMax", "ThRmseD20N1k": "ThRmseDTwentyNOnek", "ThRmseD20N16k": "ThRmseDTwentyNSixteenk",
        "ThRmseD100N1k": "ThRmseDHundredNOnek", "ThRmseD100N16k": "ThRmseDHundredNSixteenk", "DegBern160": "DegBernHundredSixty", "DegClean95Min": "DegCleanNinetyFiveMin",
        "DegClean95Max": "DegCleanNinetyFiveMax", "DegCl50At160": "DegClFiftyAtHundredSixty", "DegThBias160": "DegThBiasHundredSixty", "DegThCl95Max": "DegThClNinetyFiveMax"}


def macro(name, val, fmt="{:.2f}"):
    name = _REN.get(name, name)
    for k, v in _DIG.items(): name = name.replace(k, v)
    M[name] = val if isinstance(val, str) else fmt.format(val)


plt.rcParams.update({"font.size": 7, "axes.labelsize": 7, "axes.titlesize": 7, "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42, "lines.linewidth": 1.3, "lines.markersize": 4})
COL = {"bernoulli": "#D55E00", "cluster": "#0072B2", "dose": "#009E73"}
S["rel_se"] = S.rmse_se / S.tau
CLEAN = (S.icc == 0) & (S.het == 0) & (S.adeg == 0)


def se_of_mean(x): return np.sqrt((x ** 2).sum()) / len(x)


# ------------------------------------------------------------------ Fig 1: scaling with n (E2)
def fig_scale():
    sc = S[S.world.str.startswith("scale_")]; th = T[T.world.str.startswith("scale_")]
    fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.25))
    for deg, ls, mk in [(20, "-", "o"), (100, "--", "s")]:
        for des in ["bernoulli", "cluster"]:
            for pan, form, val in [(0, "lin_frac", "rel_rmse"), (1, "threshold", "rel_rmse"), (2, "threshold", "rel_bias")]:
                d = sc[(sc.estimator == "frac") & (sc.form == form) & (sc.r == 1.0) & (sc.design == des) & (sc.deg_param == deg)]
                g = d.groupby("n").agg(v=(val, "mean"), se=("rel_se", se_of_mean))
                ax[pan].errorbar(g.index, g.v, yerr=1.96 * g.se if val == "rel_rmse" else None, color=COL[des], ls=ls, marker=mk, capsize=1.5,
                                 label=f"{des}, $\\bar d$={deg}" if pan == 0 else None)
            tt = th[(th.design == des)]
            tt = tt.assign(deg=tt.world.str.extract(r"_d(\d+)_")[0].astype(int)); tt = tt[tt.deg == deg].groupby("n").ell_pred.mean()
            ax[0].plot(tt.index, np.sqrt(2 * tt.values / tt.index) / 2, color="k", ls=ls, lw=0.7, alpha=0.7, label="closed-form $\\Lambda$ (Prop. 1)" if (deg == 20 and des == "bernoulli") else None)
    ax[0].set_title("(a) linear"); ax[1].set_title("(b) threshold"); ax[2].set_title("(c) threshold bias")
    ticks = [1000, 2000, 4000, 8000, 16000]
    for a in ax: a.set_xscale("log"); a.set_xticks([1000, 4000, 16000]); a.set_xticklabels(["1k", "4k", "16k"]); a.minorticks_off(); a.set_xlabel("units $n$")
    ax[0].set_yscale("log"); ax[1].set_yscale("log")
    for a in ax[:2]: a.yaxis.set_minor_formatter(NullFormatter())
    for a in ax[:2]: a.set_ylabel("rel. RMSE of frac"); a.set_yticks([0.02, 0.05, 0.1, 0.2, 0.5]); a.set_yticklabels(["0.02", "0.05", "0.1", "0.2", "0.5"])
    ax[2].set_ylabel("rel. bias of frac"); ax[2].axhline(0, color="gray", lw=0.5)
    h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.17, 1, 1)); fig.savefig(f"{FIG}/fig_scale.pdf"); plt.close(fig)
    # slope of log RMSE vs log n (frac, linear exposure) per (deg, design) pooled over worlds
    for deg in (20, 100):
        for des in ("bernoulli", "cluster"):
            d = sc[(sc.estimator == "frac") & (sc.form == "lin_frac") & (sc.r == 1.0) & (sc.design == des) & (sc.deg_param == deg)]
            g = d.groupby("n").rel_rmse.mean()
            k = np.polyfit(np.log(g.index), np.log(g.values), 1)[0]
            macro(f"SlopeD{deg}{'B' if des == 'bernoulli' else 'C'}", k)
            if des == "bernoulli": macro(f"RelD{deg}N16k", g.loc[16000], "{:.3f}"); macro(f"RelD{deg}N1k", g.loc[1000], "{:.3f}")
            if des == "cluster": macro(f"RelClD{deg}N16k", g.loc[16000], "{:.3f}")
    # bias flatness under the threshold response
    d = sc[(sc.estimator == "frac") & (sc.form == "threshold") & (sc.r == 1.0) & (sc.design == "bernoulli")]
    for deg in (20, 100):
        g = d[d.deg_param == deg].groupby("n").rel_bias.mean()
        macro(f"ThBiasD{deg}Min", g.min()); macro(f"ThBiasD{deg}Max", g.max())
    g = d[d.deg_param == 20].groupby("n").rel_rmse.mean(); macro("ThRmseD20N1k", g.loc[1000]); macro("ThRmseD20N16k", g.loc[16000])
    g = d[d.deg_param == 100].groupby("n").rel_rmse.mean(); macro("ThRmseD100N1k", g.loc[1000]); macro("ThRmseD100N16k", g.loc[16000])


# ------------------------------------------------------------------ Fig 2: closed forms vs simulation (leverage, SD, bias)
def fig_theory():
    t = T.dropna(subset=["ell_emp"]).copy()
    fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.2))
    for des in ["bernoulli", "cluster"]:
        d = t[t.design == des]; ax[0].scatter(d.ell_pred, d.ell_emp, s=8, color=COL[des], label=des, alpha=0.8)
    lim = [t.ell_pred.min() * 0.8, t.ell_emp.max() * 1.25]; ax[0].plot(lim, lim, "k-", lw=0.6)
    ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_xlabel("closed-form $\\Lambda$"); ax[0].set_ylabel("simulated $\\Lambda$")
    ax[0].legend(frameon=False, loc="upper left"); ax[0].set_title("(a) leverage")
    f = S[(S.estimator == "frac") & (S.form == "lin_frac") & (S.r == 1.0) & (S.edge_q == 0)].copy()
    f["ratio"] = f.sd / f.mean_pred_se
    for des in ["bernoulli", "cluster"]:
        for icc, mk, lab in [(0.0, "o", "ICC=0"), (0.0001, "^", "ICC>0")]:
            d = f[(f.design == des) & ((f.icc == 0) if icc == 0 else (f.icc > 0))]
            ax[1].scatter(d.mean_pred_se, d.sd, s=8, color=COL[des], marker=mk, alpha=0.8, label=f"{des}, {lab}")
    lim = [f.mean_pred_se.min() * 0.8, f.sd.max() * 1.25]; ax[1].plot(lim, lim, "k-", lw=0.6)
    ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_xlabel("predicted SE"); ax[1].set_ylabel("empirical SD")
    ax[1].legend(frameon=False, fontsize=6, loc="lower right", handletextpad=0.2, borderaxespad=0.1); ax[1].set_title("(b) SD, correct model")
    # (c) bias prediction (Prop 2), Bernoulli, frac
    t2 = T[T.design == "bernoulli"]
    b = S[(S.estimator == "frac") & (S.design == "bernoulli") & (S.p == 0.5) & (S.r == 1.0) & (S.form.isin(["concave", "threshold"])) & (S.edge_q == 0)].merge(
        t2[["world", "p", "beta_g_concave", "beta_g_threshold"]], on=["world", "p"])
    b["pred_rel"] = np.where(b.form == "concave", b.beta_g_concave - 1, b.beta_g_threshold - 1) / b.tau
    for form, mk in [("concave", "o"), ("threshold", "^")]:
        d = b[b.form == form]; ax[2].scatter(d.pred_rel, d.rel_bias, s=8, marker=mk, color="#444444", alpha=0.7, label=form)
    lim = [b.pred_rel.min() - 0.05, b.pred_rel.max() + 0.05]; ax[2].plot(lim, lim, "k-", lw=0.6)
    ax[2].set_xlabel("predicted rel. bias"); ax[2].set_ylabel("simulated rel. bias"); ax[2].legend(frameon=False, loc="upper left"); ax[2].set_title("(c) bias, Bernoulli")
    fig.tight_layout(); fig.savefig(f"{FIG}/fig_theory.pdf"); plt.close(fig)
    bb = t[t.design == "bernoulli"]; cc = t[t.design == "cluster"]
    for nm, x in [("Bern", bb), ("Cl", cc)]:
        r = x.ell_emp / x.ell_pred
        macro(f"Lev{nm}Min", r.min()); macro(f"Lev{nm}Max", r.max()); macro(f"Lev{nm}Med", r.median()); macro(f"Lev{nm}N", str(len(x)), "{}")
    # clusters: ratio vs number of clusters / kappa-a^2
    cc = cc.assign(r=cc.ell_emp / cc.ell_pred)
    macro("LevClFracOneTwenty", (cc.r <= 1.2).mean() * 100, "{:.0f}")
    for des in ["bernoulli", "cluster"]:
        x = f[(f.icc == 0) & (f.het == 0) & (f.adeg == 0) & (f.design == des)]; k = "Bern" if des == "bernoulli" else "Cl"
        macro(f"SdRatio{k}Min", x.ratio.min()); macro(f"SdRatio{k}Max", x.ratio.max()); macro(f"SdRatio{k}N", str(len(x)), "{}")
        y = f[(f.icc > 0) & (f.design == des)]
        macro(f"SdRatioIcc{k}Min", y.ratio.min()); macro(f"SdRatioIcc{k}Max", y.ratio.max()); macro(f"SdRatioIcc{k}Med", y.ratio.median()); macro(f"SdRatioIcc{k}N", str(len(y)), "{}")
    d = (b.rel_bias - b.pred_rel)
    macro("BiasPredAbsMax", d.abs().max()); macro("BiasPredMedAbs", d.abs().median()); macro("BiasPredN", str(len(b)), "{}")
    macro("BiasPredCorr", np.corrcoef(b.pred_rel, b.rel_bias)[0, 1], "{:.3f}")
    b2 = S[(S.estimator == "frac") & (S.design == "bernoulli") & (S.p < 0.5) & (S.r == 1.0) & (S.form.isin(["concave", "threshold"])) & (S.edge_q == 0)].merge(
        t2[["world", "p", "beta_g_concave", "beta_g_threshold"]], on=["world", "p"])
    b2["pred_rel"] = np.where(b2.form == "concave", b2.beta_g_concave - 1, b2.beta_g_threshold - 1) / b2.tau; d2 = (b2.rel_bias - b2.pred_rel)
    macro("BiasPredLowPN", str(len(b2)), "{}"); macro("BiasPredLowPMax", d2.abs().max()); macro("BiasPredLowPMaxStan", d2[b2.graph == "stanford"].abs().max(), "{:.3f}")
    macro("BiasPredLowPMaxEgo", d2[b2.graph == "egofb"].abs().max())
    macro("BiasPredMaxZ", (d.abs() / (b.bias_se / b.tau)).max())
    macro("BiasPredFracTwoSe", ((d.abs() <= 2 * b.bias_se / b.tau).mean() * 100), "{:.0f}")
    macro("BiasPredMin", b.pred_rel.min(), "{:+.2f}"); macro("BiasPredThMax", b[b.form == "threshold"].pred_rel.max()); macro("BiasPredThMin", b[b.form == "threshold"].pred_rel.min())


# ------------------------------------------------------------------ Fig 3: degree x cluster quality (E3)
def fit_power():
    """log relRMSE = a + b log n + c log(1 + d_H) over clean Bernoulli worlds (scale + degree blocks), frac, linear exposure, r=1 (correct model)."""
    d = S[(S.world.str.startswith("scale_") | S.world.str.startswith("degree_")) & (S.estimator == "frac") & (S.form == "lin_frac") & (S.r == 1.0) & (S.design == "bernoulli")]
    X = np.column_stack([np.ones(len(d)), np.log(d.n.values), np.log(1 + d.harm_deg.values)]); y = np.log(d.rel_rmse.values)
    beta, res, *_ = np.linalg.lstsq(X, y, rcond=None); r2 = 1 - ((y - X @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    cov = np.linalg.inv(X.T @ X) * ((y - X @ beta) ** 2).sum() / (len(y) - 3)
    macro("FitNExp", beta[1], "{:.2f}"); macro("FitDExp", beta[2], "{:.2f}"); macro("FitR2", r2, "{:.3f}"); macro("FitN", str(len(d)), "{}")
    macro("FitNExpSe", np.sqrt(cov[1, 1]), "{:.2f}"); macro("FitDExpSe", np.sqrt(cov[2, 2]), "{:.2f}")
    # same for cluster designs of the scale block with correct model (reported only as a check)
    say("power fit", beta, r2)


def fig_degree():
    dg = S[S.world.str.startswith("degree")]
    fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.25), sharey=True)
    cph = {0.5: "#9ecae1", 0.8: "#3182bd", 0.95: "#08306b"}
    for pan, form in enumerate(["lin_frac", "threshold"]):
        for des in ["bernoulli", "cluster"]:
            for phi in (0.5, 0.8, 0.95):
                if des == "bernoulli" and phi != 0.8: continue
                d = dg[(dg.estimator == "frac") & (dg.form == form) & (dg.r == 1.0) & (dg.design == des) & (dg.phi == phi)]
                g = d.groupby("deg_param").agg(v=("rel_rmse", "mean"), se=("rel_se", se_of_mean))
                ax[pan].errorbar(g.index, g.v, yerr=1.96 * g.se, color=COL["bernoulli"] if des == "bernoulli" else cph[phi], marker="o", capsize=1.5,
                                 label="Bernoulli" if des == "bernoulli" else f"cluster, $\\phi$={phi}")
        d = dg[(dg.estimator == "dm") & (dg.form == form) & (dg.r == 1.0) & (dg.design == "bernoulli") & (dg.phi == 0.8)].groupby("deg_param").rel_rmse.mean()
        ax[pan].plot(d.index, d.values, color="gray", ls=":", label="dm, Bernoulli")
        ax[pan].set_xscale("log"); ax[pan].set_yscale("log"); ax[pan].set_xlabel("nominal mean degree $\\bar d$")
        ax[pan].set_xticks([5, 10, 20, 40, 80, 160]); ax[pan].set_xticklabels(["5", "10", "20", "40", "80", "160"]); ax[pan].minorticks_off()
        ax[pan].set_yticks([0.02, 0.05, 0.1, 0.2, 0.5, 1]); ax[pan].set_yticklabels(["0.02", "0.05", "0.1", "0.2", "0.5", "1"]); ax[pan].yaxis.set_minor_formatter(NullFormatter())
    ax[0].set_ylabel("relative RMSE of frac"); ax[0].set_title("(a) linear exposure"); ax[1].set_title("(b) threshold exposure")
    h, l = ax[1].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.01)); fig.tight_layout(rect=(0, 0.16, 1, 1)); fig.savefig(f"{FIG}/fig_degree.pdf"); plt.close(fig)
    b = dg[(dg.estimator == "frac") & (dg.form == "lin_frac") & (dg.r == 1.0) & (dg.design == "bernoulli") & (dg.phi == 0.8)].groupby("deg_param").rel_rmse.mean()
    macro("DegBern5", b.loc[5.0], "{:.3f}"); macro("DegBern160", b.loc[160.0], "{:.3f}")
    bw = dg[(dg.estimator == "frac") & (dg.form == "lin_frac") & (dg.r == 1.0) & (dg.design == "bernoulli")]
    k = np.polyfit(np.log(1 + bw.harm_deg.values), np.log(bw.rel_rmse.values), 1)[0]; macro("DegSlopeBern", k)
    macro("DegSlopeNWorlds", str(len(bw)), "{}")
    macro("DegBernPhiHalfAtHundredSixty", dg[(dg.estimator == "frac") & (dg.form == "lin_frac") & (dg.r == 1.0) & (dg.design == "bernoulli") & (dg.phi == 0.5) & (dg.deg_param == 160)].rel_rmse.mean(), "{:.3f}")
    r160 = dg[(dg.deg_param == 160) & (dg.estimator == "dm") & (dg.design == "bernoulli") & (dg.form == "lin_frac") & (dg.r == 1.0)]
    macro("RealDegMinHundredSixty", r160.mean_deg.min(), "{:.0f}"); macro("RealDegMaxHundredSixty", r160.mean_deg.max(), "{:.0f}")
    sc_ = S[S.world.str.startswith("scale_d100") & (S.estimator == "dm") & (S.design == "bernoulli") & (S.form == "lin_frac") & (S.r == 1.0)]
    macro("RealDegMinScale", sc_.mean_deg.min(), "{:.0f}"); macro("RealDegMaxScale", sc_.mean_deg.max(), "{:.0f}")
    c = dg[(dg.estimator == "frac") & (dg.form == "lin_frac") & (dg.r == 1.0) & (dg.design == "cluster") & (dg.phi == 0.95)].groupby("deg_param").rel_rmse.mean()
    macro("DegClean95Min", c.min(), "{:.3f}"); macro("DegClean95Max", c.max(), "{:.3f}")
    c = dg[(dg.estimator == "frac") & (dg.form == "lin_frac") & (dg.r == 1.0) & (dg.design == "cluster") & (dg.phi == 0.5)].groupby("deg_param").rel_rmse.mean()
    macro("DegCl50At160", c.loc[160.0], "{:.3f}")
    th = dg[(dg.estimator == "frac") & (dg.form == "threshold") & (dg.r == 1.0) & (dg.design == "bernoulli") & (dg.phi == 0.8)].groupby("deg_param").rel_bias.mean()
    macro("DegThBias5", th.loc[5.0], "{:.2f}"); macro("DegThBias160", th.loc[160.0], "{:.2f}")
    th = dg[(dg.estimator == "frac") & (dg.form == "threshold") & (dg.r == 1.0) & (dg.design == "cluster") & (dg.phi == 0.95)].groupby("deg_param").rel_rmse.mean()
    macro("DegThCl95Max", th.max(), "{:.3f}")


# ------------------------------------------------------------------ Fig 4: wrong graph (E6)
def fig_edge():
    e0 = S[S.world.str.startswith("edgeq")]
    if SX is not None: e0 = pd.concat([e0, SX[SX.world.str.startswith("extra_edgeq0")].assign(rel_se=lambda x: x.rmse_se / x.tau)])
    e = e0[(e0.r == 1.0) & (e0.form == "lin_frac") & (e0.p == 0.5)].copy(); e["rel_se"] = e.rmse_se / e.tau
    fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.5), sharey=True)
    for pan, gname in enumerate(["egofb", "sbm"]):
        for est, ls, c in [("frac", "-", "k"), ("dm", ":", "gray"), ("hop2", "-.", "#cc79a7"), ("count", "--", "#e69f00")]:
            for des, mk in [("bernoulli", "o"), ("cluster", "s")]:
                d = e[(e.graph == gname) & (e.estimator == est) & (e.design == des)].groupby("edge_q").agg(v=("rel_rmse", "mean"), se=("rel_se", se_of_mean))
                if len(d) == 0: continue
                ax[pan].errorbar(d.index, d.v, yerr=1.96 * d.se, ls=ls, color=c, marker=mk, ms=3.5, capsize=1.5, mfc=COL[des] if est == "frac" else "none", label=f"{est}, {des}")
        ax[pan].set_xlabel("wrong-edge fraction $q_e$"); ax[pan].set_yscale("log")
        ax[pan].set_yticks([0.05, 0.1, 0.2, 0.5, 1, 2]); ax[pan].set_yticklabels(["0.05", "0.1", "0.2", "0.5", "1", "2"]); ax[pan].yaxis.set_minor_formatter(NullFormatter())
    ax[0].set_ylabel("relative RMSE (linear exposure)"); ax[0].set_title("(a) ego-Facebook"); ax[1].set_title("(b) SBM, $n=4000$, $\\bar d=20$")
    h, l = ax[1].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.2, 1, 1)); fig.savefig(f"{FIG}/fig_edge.pdf"); plt.close(fig)
    x = e[(e.estimator == "frac") & (e.design == "bernoulli")].groupby(["graph", "edge_q"]).agg(v=("rel_rmse", "mean"), b=("rel_bias", "mean"))
    say("edge noise frac Bernoulli", x.round(3).to_string())
    for g in ("egofb", "sbm"):
        for des_, k_ in [("bernoulli", "B"), ("cluster", "C")]:
            for est_, kk in [("frac", "Frac"), ("dm", "Dm")]:
                for q in (0.0, 0.8):
                    d_ = e[(e.graph == g) & (e.design == des_) & (e.estimator == est_) & (e.edge_q == q)]
                    if len(d_): macro(f"EdgeQ{int(q*10)}{g}{k_}{kk}", d_.rel_rmse.mean())
    macro("EdgeQcount", str(e.world.nunique()), "{}")
    for g in ("egofb", "sbm"):
        for q in (0.0, 0.5, 0.8):
            if (g, q) in x.index:
                macro(f"Edge{g}Q{int(q*10)}", x.loc[(g, q), "v"], "{:.2f}")
        x2 = e[(e.estimator == "dm") & (e.design == "bernoulli") & (e.graph == g)].rel_rmse.mean(); macro(f"Edge{g}Dm", x2)


# ------------------------------------------------------------------ Tables
FORM_ROWS = [("none", "lin_frac", 0.0, 0.0), ("lin_frac", "lin_frac", 1.0, 0.0), ("lin_count", "lin_count", 1.0, 0.0), ("concave", "concave", 1.0, 0.0),
             ("threshold", "threshold", 1.0, 0.0), ("twohop", "twohop", 1.0, 0.0), ("equilib .6", "equilib", 0.0, 0.6)]
FORM_TEX = {"none": "none ($r{=}0$)", "lin_frac": "linear frac.", "lin_count": "linear count", "concave": "concave", "threshold": "threshold",
            "twohop": "two-hop", "equilib .6": "equilibrium"}


def _cell(df, form, r, rho, est, des, p=0.5):
    return df[(df.form == form) & (df.r == r) & (df.rho == rho) & (df.estimator == est) & (df.design == des) & (df.p == p)]


def tab_est(df, ests, val, fname, designs=("bernoulli", "cluster"), p=0.5, signed=False, bold=True):
    cols = "".join("r" for _ in ests)
    L = [r"\begin{tabular}{ll" + cols + "}", r"\toprule", "design & outcome model & " + " & ".join(f"\\textsf{{{e}}}" for e in ests) + r" \\", r"\midrule"]
    for des in designs:
        for lab, form, r, rho in FORM_ROWS:
            vals = []; texts = []
            for e in ests:
                d = _cell(df, form, r, rho, e, des, p)
                if len(d) == 0 or d[val].isna().all(): vals.append(np.nan); texts.append("--"); continue
                v = d[val].mean(); vals.append(v)
                t = (f"{v:+.2f}" if signed else f"{v:.2f}") + ("$^\\dagger$" if d.R_valid.sum() / d.R.sum() < 0.999 else "")
                texts.append(t)
            if bold and not signed and np.isfinite(vals).any():
                j = int(np.nanargmin(np.abs(vals))); texts[j] = f"\\textbf{{{texts[j]}}}"
            L.append((des.capitalize() if lab == "none" else "") + " & " + FORM_TEX[lab] + " & " + " & ".join(texts) + r" \\")
        if des != designs[-1]: L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(f"{TAB}/{fname}.tex", "w").write("\n".join(L) + "\n")


def tables_real():
    ests = ["dm", "frac", "count", "hop2", "poly3", "ridge", "gbm", "hajek"]
    ests_all = ["dm", "frac", "count", "fracdeg", "hop2", "poly3", "ridge", "gbm", "hajek"]
    for g in ("stanford", "egofb"):
        df = S[S.world.str.startswith(f"real_{g}")]
        tab_est(df, ests_all, "rel_rmse", f"tab_real_{g}_rmse"); tab_est(df, ests_all, "rel_bias", f"tab_real_{g}_bias", signed=True, bold=False)
    # hajek defined fraction
    for g in ("stanford", "egofb"):
        df = S[S.world.str.startswith(f"real_{g}") & (S.estimator == "hajek") & (S.p == 0.5)]
        for des in ("bernoulli", "cluster"):
            x = df[(df.design == des)]; macro(f"HajekValid{g}{des}", 100 * x.R_valid.sum() / x.R.sum(), "{:.0f}")


def table_coverage():
    """coverage of nominal-95% intervals (HC1 / cluster-robust). Regimes (p=0.5, true graph observed):
    A correct form, clean nuisance; B correct form, community baseline only (icc>0); C correct form, other nuisance (het/degree baseline, realistic);
    D misspecified form (all nuisances)."""
    correct = {"frac": ["lin_frac"], "count": ["lin_count"], "hop2": ["lin_frac", "twohop"], "poly3": ["lin_frac"], "dm": []}
    ests = ["dm", "frac", "count", "hop2", "poly3"]
    base = S[(S.p == 0.5) & (S.edge_q == 0) & (S.cluster_cap == 1 / 40) & ~S.world.str.startswith("cap")]
    rows = []
    regs = [("A", "A: correct form, clean"), ("B", "B: correct form, community baseline"), ("C", "C: correct form, realistic nuisance"), ("D", "D: misspecified form")]
    L = [r"\begin{tabular}{llrrrrr}", r"\toprule", r"regime & design & " + " & ".join(f"\\textsf{{{e}}}" for e in ests) + r" \\", r"\midrule"]
    for reg, lab in regs:
        for des in ("bernoulli", "cluster"):
            cells = []
            for e in ests:
                d = base[(base.estimator == e) & (base.design == des)]
                is_c = ((d.form == "lin_frac") & (d.r == 0)) | (d.form.isin(correct[e]) & (d.r > 0))
                clean = (d.icc == 0) & (d.het == 0) & (d.adeg == 0)
                comm = (d.icc > 0) & (d.het == 0) & (d.adeg == 0)
                if reg == "A": x = d[is_c & clean]
                elif reg == "B": x = d[is_c & comm]
                elif reg == "C": x = d[is_c & ~clean & ~comm]
                else: x = d[~is_c]
                if len(x) == 0: cells.append("--"); continue
                cells.append(f"{x.cover_hc.mean():.2f}/{x.cover_cl.mean():.2f}")
                rows.append((reg, des, e, len(x), x.cover_hc.mean(), x.cover_cl.mean(), x.cover_hc.min(), x.cover_cl.min()))
            L.append((lab if des == "bernoulli" else "") + " & " + des + " & " + " & ".join(cells) + r" \\")
        if reg != "D": L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(f"{TAB}/tab_coverage.tex", "w").write("\n".join(L) + "\n")
    C = pd.DataFrame(rows, columns=["regime", "design", "est", "ncells", "hc", "cl", "hc_min", "cl_min"])
    say("coverage table\n", C.round(3).to_string())
    for _, r_ in C[(C.est == "frac")].iterrows():
        k = f"Cov{r_.regime}{'B' if r_.design == 'bernoulli' else 'C'}"
        macro(k + "HC", r_.hc); macro(k + "CR", r_.cl); macro(k + "N", str(int(r_.ncells)), "{}")
    rl = S[S.world.str.startswith("real_") & (S.p == 0.5) & (S.estimator == "frac") & (S.form == "lin_frac") & (S.r == 1.0)]
    for des, k in (("bernoulli", "B"), ("cluster", "C")):
        x = rl[rl.design == des]; macro(f"CovReal{k}HC", x.cover_hc.mean()); macro(f"CovReal{k}CR", x.cover_cl.mean())
    return C


def table_nuis():
    n = S[S.world.str.startswith("nuis") & (S.r == 1.0) & (S.estimator == "frac") & (S.form == "lin_frac")].copy()
    b0 = S[S.world.str.startswith("scale_d20_n4000") & (S.r == 1.0) & (S.estimator == "frac") & (S.form == "lin_frac")].copy()
    n = pd.concat([n, b0])
    n["setting"] = n.world.str.replace(r"_s\d$", "", regex=True)
    def lab(w):
        if w.startswith("scale"): return "base (clean, $\\sigma{=}1$)"
        k = w.split("_")[1]
        for nm, tex in [("sigma", "noise $\\sigma$"), ("icc", "community ICC $\\rho$"), ("het", "direct-effect het. $\\eta$"), ("adeg", "degree baseline $\\zeta$")]:
            if k.startswith(nm): return f"{tex} $={k[len(nm):]}$"
    n["lab"] = n.setting.map(lab)
    order = ["base (clean, $\\sigma{=}1$)"] + [lab(f"nuis_{k}{v}") for k, vs in [("sigma", (0.5, 2.0, 4.0)), ("icc", (0.3, 0.6, 0.9)), ("het", (0.4, 0.8)), ("adeg", (0.5, 1.0))] for v in vs]
    L = [r"\begin{tabular}{lrrrrrrrr}", r"\toprule", r" & \multicolumn{4}{c}{Bernoulli} & \multicolumn{4}{c}{cluster} \\", r"setting & rel.\ RMSE & bias & HC1 & CR & rel.\ RMSE & bias & HC1 & CR \\", r"\midrule"]
    for o in order:
        row = []
        for des in ("bernoulli", "cluster"):
            d = n[(n.lab == o) & (n.design == des)]
            row += [f"{d.rel_rmse.mean():.3f}", f"{d.rel_bias.mean():+.3f}", f"{d.cover_hc.mean():.2f}", f"{d.cover_cl.mean():.2f}"]
        L.append(o + " & " + " & ".join(row) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(f"{TAB}/tab_nuis.tex", "w").write("\n".join(L) + "\n")
    for des, k in [("bernoulli", "B"), ("cluster", "C")]:
        for icc in (0.3, 0.9):
            d = n[(n.lab == f"community ICC $\\rho$ $={icc}$") & (n.design == des)]
            macro(f"Icc{int(icc*10)}Rel{k}", d.rel_rmse.mean(), "{:.3f}"); macro(f"Icc{int(icc*10)}Hc{k}", d.cover_hc.mean()); macro(f"Icc{int(icc*10)}Cr{k}", d.cover_cl.mean())
        d = n[(n.lab == "base (clean, $\\sigma{=}1$)") & (n.design == des)]; macro(f"Icc0Rel{k}", d.rel_rmse.mean(), "{:.3f}")
        d = n[(n.lab == "direct-effect het. $\\eta$ $=0.8$") & (n.design == des)]; macro(f"Het8Bias{k}", d.rel_bias.mean(), "{:+.3f}")
        macro(f"Het8Rel{k}", d.rel_rmse.mean(), "{:.3f}")


def table_cap():
    c = S[S.world.str.startswith("cap_") & (S.r == 1.0) & (S.estimator.isin(["dm", "frac", "hajek"])) & (S.form.isin(["lin_frac", "threshold"]))].copy()
    # default cap (1/40) from the main grid
    d0 = S[((S.world.str.startswith("real_stanford")) | (S.world.str.startswith("real_egofb"))) & (S.p == 0.5) & (S.design == "cluster") & (S.r == 1.0) &
           (S.estimator.isin(["dm", "frac", "hajek"])) & (S.form.isin(["lin_frac", "threshold"]))]
    d1 = SX[SX.world.str.startswith("extra_edgeq0_sbm") & (SX.design == "cluster") & (SX.p == 0.5) & (SX.r == 1.0) & (SX.estimator.isin(["dm", "frac", "hajek"])) & (SX.form.isin(["lin_frac", "threshold"]))] if SX is not None else None
    c = pd.concat([c, d0] + ([d1] if d1 is not None else []))
    c["graph2"] = c.graph
    L = [r"\begin{tabular}{llrrrrrr}", r"\toprule", r"graph & max.\ cluster size & clusters & cut & \textsf{dm} & \textsf{frac} & \textsf{hajek} & \textsf{frac} bias \\", r"\midrule"]
    rows = []
    for g in ("stanford", "egofb", "sbm"):
        for cap in sorted(c[c.graph == g].cluster_cap.unique(), reverse=True):
            x = c[(c.graph == g) & (c.cluster_cap == cap)]
            lin = x[x.form == "lin_frac"]
            if len(lin) == 0: continue
            def v(e, f="lin_frac", col="rel_rmse"):
                y = x[(x.estimator == e) & (x.form == f)]; return y[col].mean()
            L.append(f"{g} & $n/{int(round(1/cap))}$ & {lin.n_clusters.mean():.0f} & {lin.cut.mean():.2f} & {v('dm'):.2f} & {v('frac'):.2f} & {v('hajek'):.2f} & {v('frac', col='rel_bias'):+.2f} \\\\")
            rows.append((g, cap, lin.n_clusters.mean(), lin.cut.mean(), v("dm"), v("frac"), v("hajek")))
        L.append(r"\midrule")
    L[-1] = r"\bottomrule"; L.append(r"\end{tabular}")
    open(f"{TAB}/tab_cap.tex", "w").write("\n".join(L) + "\n")
    R_ = pd.DataFrame(rows, columns=["g", "cap", "K", "cut", "dm", "frac", "hajek"]); say("cap table", R_.round(3).to_string())
    for _, r_ in R_[R_.g == "stanford"].iterrows(): macro(f"CapStan{int(round(1 / r_.cap))}", r_.frac)
    for _, r_ in R_[R_.g == "egofb"].iterrows(): macro(f"CapEgo{int(round(1 / r_.cap))}", r_.frac)


def table_family():
    f = S[S.world.str.startswith("family") & (S.r == 1.0) & (S.estimator.isin(["dm", "frac", "count", "hop2"])) & (S.form.isin(["lin_frac", "lin_count"]))].copy()
    L = [r"\begin{tabular}{llrrrrrr}", r"\toprule", r"graph & $\bar d$ & $d_H$ & model & \textsf{dm} & \textsf{frac} & \textsf{count} & \textsf{hop2} \\", r"\midrule"]
    for g, gl in [("er", "ER"), ("ba", "BA"), ("ws", "WS"), ("sbm", "SBM")]:
        for deg in (10, 40):
            for form, fl in [("lin_frac", "frac."), ("lin_count", "count")]:
                x = f[(f.graph == g) & (f.deg_param == deg) & (f.design == "bernoulli") & (f.form == form)]
                vals = [x[x.estimator == e].rel_rmse.mean() for e in ["dm", "frac", "count", "hop2"]]
                j = int(np.argmin(vals)); tx = [f"{v:.2f}" for v in vals]; tx[j] = f"\\textbf{{{tx[j]}}}"
                L.append(f"{gl} & {deg} & {x.harm_deg.mean():.1f} & {fl} & " + " & ".join(tx) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(f"{TAB}/tab_family.tex", "w").write("\n".join(L) + "\n")


def crossover():
    """smallest spillover ratio r* at which frac has lower RMSE than dm (linear-in-fraction response; r grid 0,0.5,1,2; linear interpolation)."""
    rows = []
    for (w, des, p), d in S[(S.form == "lin_frac") & (S.edge_q == 0) & (S.estimator.isin(["dm", "frac"]))].groupby(["world", "design", "p"]):
        if d.cluster_cap.iloc[0] != 1 / 40 or p != 0.5: continue
        dm = d[d.estimator == "dm"].set_index("r").rmse; fr = d[d.estimator == "frac"].set_index("r").rmse
        if len(dm) < 4: continue
        diff = (dm - fr).sort_index()
        rs = diff.index.values; dv = diff.values
        if dv[0] > 0: rstar = 0.0
        else:
            k = np.argmax(dv > 0) if (dv > 0).any() else None
            rstar = np.nan if k is None else rs[k - 1] + (0 - dv[k - 1]) * (rs[k] - rs[k - 1]) / (dv[k] - dv[k - 1])
        rows.append(dict(world=w, design=des, graph=d.graph.iloc[0], n=d.n.iloc[0], deg=d.mean_deg.iloc[0], icc=d.icc.iloc[0], rstar=rstar,
                         frac_rmse=fr.iloc[0], dm_rmse0=dm.loc[0.0]))
    X = pd.DataFrame(rows)
    # prediction from r=0 cell alone: r* = sqrt(RMSE_frac^2 - RMSE_dm(r=0)^2) for Bernoulli designs (DM bias equals r exactly)
    X["rstar_pred"] = np.sqrt(np.maximum(X.frac_rmse ** 2 - X.dm_rmse0 ** 2, 0))
    X.to_csv(f"{RES}/crossover.csv", index=False)
    B = X[X.design == "bernoulli"]; C = X[X.design == "cluster"]
    say("crossover r* (Bernoulli): ", B.rstar.describe().round(3).to_dict()); say("crossover r* (cluster): ", C.rstar.describe().round(3).to_dict())
    for nm, x in [("B", B), ("C", C)]:
        macro(f"RstarMin{nm}", x.rstar.min()); macro(f"RstarMed{nm}", x.rstar.median()); macro(f"RstarMax{nm}", x.rstar.max()); macro(f"RstarN{nm}", str(len(x)), "{}")
        macro(f"RstarFrac0{nm}", (x.rstar == 0).sum(), "{:.0f}")
    macro("RstarPredCorr", np.corrcoef(B.rstar.dropna(), B.loc[B.rstar.notna(), "rstar_pred"])[0, 1])
    macro("RstarPredMaxAbs", (B.rstar - B.rstar_pred).abs().max())
    for g in ("stanford", "egofb"):
        for des, k in [("bernoulli", "B"), ("cluster", "C")]:
            x = X[(X.graph == g) & (X.design == des)]
            macro(f"Rstar{g}{k}", x.rstar.mean())
    return X


def estimator_summary():
    """overall comparison across all cells of the main grid with p=0.5, edge_q=0, r in {0.5,1,2} or equilibrium."""
    b = S[(S.p == 0.5) & (S.edge_q == 0) & (S.estimator != "hajek") & (S.estimator != "gbm") & (S.cluster_cap == 1 / 40) & ~(S.world.str.startswith("cap"))]
    b = b[((b.r > 0) | (b.form == "equilib"))]
    piv = b.pivot_table(index=["world", "design", "form", "r", "rho"], columns="estimator", values="rmse")
    say("cells compared:", len(piv))
    ests = ["dm", "frac", "count", "fracdeg", "hop2", "poly3", "ridge"]
    win = piv[ests].idxmin(axis=1).value_counts()
    say("winner counts\n", win.to_string())
    for des in ("bernoulli", "cluster"):
        sub = piv.xs(des, level="design")
        w = sub[ests].idxmin(axis=1).value_counts(normalize=True) * 100
        say(des, w.round(1).to_dict())
        for e in ests: macro(f"Win{e}{'B' if des == 'bernoulli' else 'C'}", w.get(e, 0.0), "{:.0f}")
        macro(f"CellsN{'B' if des == 'bernoulli' else 'C'}", str(len(sub)), "{}")
        # frac vs dm
        macro(f"FracBeatsDm{'B' if des == 'bernoulli' else 'C'}", (sub.frac < sub.dm).mean() * 100, "{:.0f}")
        thr = sub.index.get_level_values("form") == "threshold"
        macro(f"FracBeatsDmThr{'B' if des == 'bernoulli' else 'C'}", (sub.frac[thr] < sub.dm[thr]).mean() * 100, "{:.0f}")
        macro(f"FracBeatsDmOth{'B' if des == 'bernoulli' else 'C'}", (sub.frac[~thr] < sub.dm[~thr]).mean() * 100, "{:.0f}")
        macro(f"FracBeatsDmNWorlds{'B' if des == 'bernoulli' else 'C'}", str(sub.index.get_level_values("world").nunique()), "{}")
        macro(f"FracToBestMed{'B' if des == 'bernoulli' else 'C'}", (sub.frac / sub[ests].min(axis=1)).median())
        for e in ("hop2", "poly3", "ridge", "fracdeg"):
            macro(f"{e}OverFracMed{'B' if des == 'bernoulli' else 'C'}", (sub[e] / sub.frac).median())
            macro(f"{e}WorseThanFrac{'B' if des == 'bernoulli' else 'C'}", (sub[e] > sub.frac).mean() * 100, "{:.0f}")
    macro("CellsN", str(len(piv)), "{}")
    w = [float(M[f"{e}WorseThanFrac{k}".replace("2", "Two").replace("3", "Three")].replace("%", "")) for e in ("hop2", "poly3", "ridge") for k in ("B", "C")]
    macro("FracdegWorseMinMax", "", "{}")
    macro("FlexWorseMin", min(w), "{:.0f}"); macro("FlexWorseMax", max(w), "{:.0f}")
    return piv


def gbm_summary():
    g = S[(S.estimator.isin(["gbm", "frac", "dm", "poly3", "ridge"])) & (S.r == 1.0) & (S.p == 0.5) & (S.edge_q == 0) & (S.form.isin(["lin_frac", "threshold"])) & (S.cluster_cap == 1 / 40) & ~S.world.str.startswith("cap")]
    keep = g[g.estimator == "gbm"][["world", "design", "form"]].drop_duplicates()
    g = g.merge(keep, on=["world", "design", "form"])
    x = g.pivot_table(index=["design", "form"], columns="estimator", values=["rel_rmse", "rel_bias"], aggfunc="mean")
    say("gbm vs others (mean over worlds with gbm)\n", x.round(3).to_string(), "\nnworlds", g.world.nunique())
    macro("GbmWorlds", str(g.world.nunique()), "{}")
    for des in ("bernoulli", "cluster"):
        for form in ("lin_frac", "threshold"):
            for e in ("gbm", "frac"):
                macro(f"Gbm{e}{des[:1].upper()}{form[:3]}Rmse", x.loc[(des, form), ("rel_rmse", e)], "{:.2f}")
                macro(f"Gbm{e}{des[:1].upper()}{form[:3]}Bias", x.loc[(des, form), ("rel_bias", e)], "{:+.2f}")


def extras():
    if SX is None: return
    X = SX.copy(); X["rel_se"] = X.rmse_se / X.tau
    say("extras worlds", sorted(X.world.unique()))
    ests = ["dm", "frac", "poly3", "ridge", "gbm", "oracle", "hop2"]
    for name in sorted(set(X.world.str.replace(r"_s\d$", "", regex=True))):
        x = X[(X.world.str.replace(r"_s\d$", "", regex=True) == name) & (X.p == 0.5) & (X.r == 1.0) & (X.form.isin(["lin_frac", "concave", "threshold", "twohop"]))]
        if len(x) == 0: continue
        say(name); say(x.pivot_table(index=["design", "form"], columns="estimator", values="rel_rmse").round(3).to_string())
        say(x.pivot_table(index=["design", "form"], columns="estimator", values="rel_bias").round(3).to_string())
    # table: dose design vs bernoulli vs cluster on Stanford + SBM d100: frac, poly3, ridge, gbm, oracle
    L = [r"\begin{tabular}{lllrrrrrr}", r"\toprule", r"graph & design & outcome & \textsf{dm} & \textsf{frac} & \textsf{poly3} & \textsf{ridge} & \textsf{gbm} & \textsf{oracle} \\", r"\midrule"]
    for gname, gl in [("stanford", "Stanford3"), ("sbm_d100", "SBM $\\bar d{=}100$")]:
        x = X[(X.world.str.replace(r"_s\d$", "", regex=True) == f"extra_{gname}") & (X.r == 1.0) & (X.form.isin(["concave", "threshold"]))]
        for des in ("bernoulli", "cluster", "dose"):
            for form in ("concave", "threshold"):
                y = x[(x.design == des) & (x.form == form)]
                tx = []
                for e in ["dm", "frac", "poly3", "ridge", "gbm", "oracle"]:
                    z = y[y.estimator == e]; tx.append(f"{z.rel_rmse.mean():.2f}" if len(z) and z.rel_rmse.notna().any() else "--")
                L.append(f"{gl if (des == 'bernoulli' and form == 'concave') else ''} & {des} & {form} & " + " & ".join(tx) + r" \\")
        L.append(r"\midrule")
    L[-1] = r"\bottomrule"; L.append(r"\end{tabular}")
    open(f"{TAB}/tab_extra.tex", "w").write("\n".join(L) + "\n")
    # macros for the appendix text
    def xm(g, des, form, est, col="rel_rmse"):
        y = X[(X.world.str.replace(r"_s\d$", "", regex=True) == f"extra_{g}") & (X.design == des) & (X.form == form) & (X.estimator == est) & (X.r == 1.0) & (X.p == 0.5)]
        return y[col].mean()
    for des, k in [("bernoulli", "Bern"), ("cluster", "Cl"), ("dose", "Dose")]:
        for form, f3 in [("threshold", "Thr"), ("concave", "Con"), ("lin_frac", "Lin")]:
            for est, e3 in [("frac", "Frac"), ("oracle", "Oracle"), ("poly3", "Poly"), ("gbm", "Gbm")]:
                if est == "gbm" and form == "concave": continue
                macro(f"XSbm{k}{f3}{e3}", xm("sbm_d100", des, form, est)); macro(f"XStan{k}{f3}{e3}", xm("stanford", des, form, est))
    macro("XStanBernConOracleBias", xm("stanford", "bernoulli", "concave", "oracle", "rel_bias"), "{:+.2f}")
    ph = X[X.world.str.startswith("extra_phigh")]
    say("p high\n", ph[(ph.r == 1.0) & (ph.estimator.isin(["dm", "frac"]))].pivot_table(index=["world", "p", "form"], columns="estimator", values=["rel_rmse", "rel_bias"]).round(3).to_string())


def p_ablation():
    """Bernoulli treatment probability on the real graphs: relative RMSE / bias of frac for forms; p in {0.1,0.25,0.5} (main) and {0.75,0.9} (extra)."""
    A = S[S.world.str.startswith("real_") & (S.design == "bernoulli") & (S.r == 1.0) & (S.estimator == "frac") & (S.form.isin(["lin_frac", "concave", "threshold"]))]
    if SX is not None:
        B = SX[SX.world.str.startswith("extra_phigh") & (SX.r == 1.0) & (SX.estimator == "frac") & (SX.form.isin(["lin_frac", "concave", "threshold"]))]
        A = pd.concat([A, B])
    x = A.groupby(["graph", "form", "p"]).agg(rel_rmse=("rel_rmse", "mean"), rel_bias=("rel_bias", "mean")).round(3)
    say("p ablation\n", x.to_string())
    L = [r"\begin{tabular}{llrrrrr}", r"\toprule", r"graph & outcome & $p{=}.1$ & $.25$ & $.5$ & $.75$ & $.9$ \\", r"\midrule"]
    for g, gl in [("stanford", "Stanford3"), ("egofb", "ego-Facebook")]:
        for form in ("lin_frac", "concave", "threshold"):
            row = []
            for p in (0.1, 0.25, 0.5, 0.75, 0.9):
                y = A[(A.graph == g) & (A.form == form) & (A.p == p)]
                row.append(f"{y.rel_rmse.mean():.2f} ({y.rel_bias.mean():+.2f})" if len(y) else "--")
            L.append(f"{gl if form == 'lin_frac' else ''} & {form.replace('_', ' ')} & " + " & ".join(row) + r" \\")
        L.append(r"\midrule")
    L[-1] = r"\bottomrule"; L.append(r"\end{tabular}")
    open(f"{TAB}/tab_p.tex", "w").write("\n".join(L) + "\n")


def misc():
    st = S[S.world.str.startswith("real_stanford") & (S.p == 0.5)]
    def v(df, est, des, form, r, rho, col): 
        d = df[(df.estimator == est) & (df.design == des) & (df.form == form) & (df.r == r) & (df.rho == rho)]; return d[col].mean()
    for des, k in [("bernoulli", "Bern"), ("cluster", "Cl")]:
        macro(f"StanfordLinFrac{k}", v(st, "frac", des, "lin_frac", 1.0, 0.0, "rel_rmse"))
        macro(f"StanfordNoneFrac{k}", v(st, "frac", des, "lin_frac", 0.0, 0.0, "rel_rmse")); macro(f"StanfordNoneDm{k}", v(st, "dm", des, "lin_frac", 0.0, 0.0, "rel_rmse"))
        macro(f"StanfordThrFrac{k}", v(st, "frac", des, "threshold", 1.0, 0.0, "rel_rmse")); macro(f"StanfordThrFracBias{k}", v(st, "frac", des, "threshold", 1.0, 0.0, "rel_bias"), "{:+.2f}")
        macro(f"StanfordEquilFracBias{k}", v(st, "frac", des, "equilib", 0.0, 0.6, "rel_bias"), "{:+.2f}")
        macro(f"StanfordTwohopHopBias{k}", v(st, "hop2", des, "twohop", 1.0, 0.0, "rel_bias"), "{:+.2f}"); macro(f"StanfordTwohopFracBias{k}", v(st, "frac", des, "twohop", 1.0, 0.0, "rel_bias"), "{:+.2f}")
        macro(f"StanfordTwohopHopRmse{k}", v(st, "hop2", des, "twohop", 1.0, 0.0, "rel_rmse")); macro(f"StanfordTwohopFracRmse{k}", v(st, "frac", des, "twohop", 1.0, 0.0, "rel_rmse"))
    macro("StanfordHopBiasAbs", v(st, "hop2", "bernoulli", "lin_frac", 1.0, 0.0, "bias"), "{:+.2f}"); macro("StanfordHopBiasRel", v(st, "hop2", "bernoulli", "lin_frac", 1.0, 0.0, "rel_bias"), "{:+.2f}")
    for est, k in [("frac", "Frac"), ("hop2", "Hop"), ("count", "Count")]:
        d = st[(st.estimator == est) & (st.design == "bernoulli") & (st.form == "lin_frac") & (st.r == 1.0)]; macro(f"StanfordLev{k}", (d.mean_lev * d.n).mean(), "{:.0f}")
    eg = S[S.world.str.startswith("real_egofb") & (S.p == 0.5)]
    for des, k in [("bernoulli", "Bern"), ("cluster", "Cl")]:
        macro(f"EgofbLinFrac{k}", v(eg, "frac", des, "lin_frac", 1.0, 0.0, "rel_rmse"))
    dm = S[(S.estimator == "dm") & (S.design == "bernoulli") & (S.p == 0.5) & (S.form == "lin_frac") & (S.r == 1.0) & (S.edge_q == 0)]
    macro("DmRelBMin", dm.rel_rmse.min()); macro("DmRelBMax", dm.rel_rmse.max()); macro("DmRelBN", str(len(dm)), "{}")
    dd = S[(S.estimator == "dm") & (S.design == "bernoulli") & (S.p == 0.5) & ((S.r > 0) | (S.form == "equilib")) & (S.edge_q == 0)]
    macro("DmCoverMaxBern", dd.cover_hc.max()); macro("DmCoverCellsBern", str(len(dd)), "{}")
    pb = pd.read_csv(f"{RES}/proj_bias.csv")
    q = pb[(pb.world == "real_stanford_s0") & (pb.estimator == "hop2") & (pb.form == "lin_frac") & (pb.r == 1.0) & (pb.design == "bernoulli") & (pb.p == 0.5)]
    macro("ProjHopBiasStan", q.proj_bias.iloc[0], "{:+.2f}"); macro("ProjHopBiasStanSe", q.proj_bias_sd.iloc[0] / np.sqrt(q.K.iloc[0]), "{:.2f}")
    e1 = S[(S.world == "real_stanford_s0") & (S.estimator == "hop2") & (S.form == "lin_frac") & (S.r == 1.0) & (S.design == "bernoulli") & (S.p == 0.5)]
    macro("EmpHopBiasStan", e1.bias.iloc[0], "{:+.2f}"); macro("EmpHopBiasStanSe", e1.bias_se.iloc[0], "{:.2f}")
    t_ = T.dropna(subset=["ell_emp"]); r_ = t_.ell_emp / t_.ell_pred
    for des, k in [("bernoulli", "Bern"), ("cluster", "Cl")]:
        x = r_[t_.design == des]; macro(f"LevAtLeast{k}", str(int((x >= 1.0).sum())), "{}"); macro(f"LevTotal{k}", str(len(x)), "{}")
        macro(f"LevMin3{k}", x.min(), "{:.3f}")
    sc4 = S[S.world.str.startswith("scale_d100_n4000") & (S.design == "bernoulli") & (S.form == "twohop") & (S.r == 1.0)]
    for e_, k in [("frac", "Frac"), ("hop2", "Hop")]:
        macro(f"ScaleTwohop{k}Bias", sc4[sc4.estimator == e_].rel_bias.mean(), "{:+.2f}"); macro(f"ScaleTwohop{k}Rmse", sc4[sc4.estimator == e_].rel_rmse.mean())
    import glob
    for g in ("stanford", "egofb"):
        for des, di in [("Bern", 0), ("Cl", 1)]:
            dd_ = pd.read_csv(f"{RES}/raw/real_{g}_s0.diag.csv.gz"); x = dd_[dd_.design == di]
            macro(f"{g.capitalize()}GNinety{des}", x.frac_g90.mean(), "{:.2f}")
            if des == "Bern": macro(f"{g.capitalize()}Exposed", x.n_exp1.mean(), "{:.0f}")
    h_ = S[(S.estimator == "hajek") & (S.design == "bernoulli") & (S.deg_param >= 20) & (S.edge_q == 0)]; u_ = 1 - h_.R_valid / h_.R
    macro("HajekUndefBernMin", np.floor(u_.groupby([h_.graph, h_.deg_param, h_.world]).mean().min() * 100), "{:.0f}")
    macro("StanfordPolyThrBern", v(st, "poly3", "bernoulli", "threshold", 1.0, 0.0, "rel_rmse")); macro("StanfordPolyConBern", v(st, "poly3", "bernoulli", "concave", 1.0, 0.0, "rel_rmse"))
    macro("StanfordConFracBern", v(st, "frac", "bernoulli", "concave", 1.0, 0.0, "rel_rmse"))
    macro("StanfordGsdBern", pd.read_csv(f"{RES}/raw/real_stanford_s0.diag.csv.gz").query("design == 0").gsd.mean(), "{:.2f}")
    # treatment-probability ablation numbers (Appendix Table p)
    A_ = S[S.world.str.startswith("real_") & (S.design == "bernoulli") & (S.r == 1.0) & (S.estimator == "frac")]
    if SX is not None: A_ = pd.concat([A_, SX[SX.world.str.startswith("extra_phigh") & (SX.r == 1.0) & (SX.estimator == "frac")]])
    def pb_(g, form, p): return A_[(A_.graph == g) & (A_.form == form) & (A_.p == p)].rel_bias.mean()
    macro("PThrNearZeroMax", max(abs(pb_(g, "threshold", p)) for g in ("stanford", "egofb") for p in (0.25, 0.75)), "{:.2f}")
    macro("PThrHalfStan", pb_("stanford", "threshold", 0.5), "{:+.2f}"); macro("PThrHalfEgo", pb_("egofb", "threshold", 0.5), "{:+.2f}")
    macro("PConcLowEgo", pb_("egofb", "concave", 0.1), "{:+.2f}"); macro("PConcHighEgo", pb_("egofb", "concave", 0.9), "{:+.2f}")
    macro("PConcLowStan", pb_("stanford", "concave", 0.1), "{:+.2f}"); macro("PConcHighStan", pb_("stanford", "concave", 0.9), "{:+.2f}")
    for g, G in (("real_stanford_s0", "Stanford"), ("real_egofb_s0", "Egofb")):
        tt = T[(T.world == g) & (T.design == "bernoulli") & (T.p == 0.5)]
        macro(f"{G}ThrPred", ((tt.beta_g_threshold - 1) / 2).iloc[0], "{:+.2f}")
    macro("EgofbThrSim", v(eg, "frac", "bernoulli", "threshold", 1.0, 0.0, "rel_bias"), "{:+.2f}")
    # hajek vs frac where hajek is defined, cluster designs, main grid
    hz = S[(S.p == 0.5) & (S.edge_q == 0) & (S.design == "cluster") & (S.estimator.isin(["hajek", "frac"])) & (S.cluster_cap == 1 / 40) & ~S.world.str.startswith("cap")]
    hp = hz.pivot_table(index=["world", "form", "r", "rho"], columns="estimator", values="rmse").dropna()
    macro("HajekWorseFracCl", (hp.hajek > hp.frac).mean() * 100, "{:.0f}"); macro("HajekCellsCl", str(len(hp)), "{}")
    for g, G in (("stanford", "Stanford"), ("egofb", "Egofb")):
        for des, k in (("bernoulli", "Bern"), ("cluster", "Cl")):
            x = S[S.world.str.startswith(f"real_{g}") & (S.p == 0.5) & (S.r == 1.0) & (S.estimator == "frac") & (S.form == "lin_frac") & (S.design == des)].rel_rmse
            macro(f"{G}WorldMin{k}", x.min(), "{:.3f}"); macro(f"{G}WorldMax{k}", x.max(), "{:.3f}")
    macro("StanfordTau", st[(st.form == "lin_frac") & (st.r == 1.0)].tau.mean(), "{:.0f}")
    cb = S[S.world.str.startswith("nuis_adeg1.0") & (S.estimator == "count") & (S.design == "bernoulli") & (S.form == "lin_frac") & (S.r == 1.0)]; macro("CountBiasAdegRel", cb.rel_bias.mean(), "{:+.2f}")
    # prediction range of closed-form bias
    t2 = T[T.design == "bernoulli"]
    hm = f"{RES}/het_mechanism.json"
    if os.path.exists(hm):
        h = json.load(open(hm))
        for k, vv in h.items():
            macro("Het" + k, vv, "{:+.3f}")
        for k_ in ("None", "IccOnly", "AdegOnly", "HetOnly", "All"):
            for d_ in ("Bern",):
                if f"MechHop{k_}{d_}" in h: macro(f"HetHop{k_}{d_}", h[f"MechHop{k_}{d_}"], "{:+.2f}")
        macro("HetMechHetOnlyClRel", h["MechHetOnlyCl"] / S[(S.world == "real_stanford_s0") & (S.form == "lin_frac") & (S.r == 1.0)].tau.iloc[0], "{:+.2f}")


def tab_graphs():
    import glob
    rows = []
    for nm, lab in [("real_stanford_s0", "Stanford3"), ("real_egofb_s0", "ego-Facebook"), ("family_sbm_d10_s0", "SBM $\\bar d{=}10$"), ("family_sbm_d40_s0", "SBM $\\bar d{=}40$"),
                    ("family_er_d40_s0", "ER $\\bar d{=}40$"), ("family_ba_d40_s0", "BA $\\bar d{=}40$"), ("family_ws_d40_s0", "WS $\\bar d{=}40$")]:
        m = json.load(open(f"{RES}/raw/{nm}.meta.json"))
        rows.append(f"{lab} & {m['n']:,} & {m['n_edges']:,} & {m['mean_degree']:.1f} & {m['harmonic_degree']:.1f} & {m['n_clusters']} & {m['design_info'][-1]['cut_fraction'] if m['design_info'][-1]['design']['kind'] == 'cluster' else m['design_info'][1]['cut_fraction']:.2f} \\\\".replace(",", "{,}"))
    L = [r"\begin{tabular}{lrrrrrr}", r"\toprule", r"graph & $n$ & edges & mean deg. & $d_H$ & clusters & cut share \\", r"\midrule"] + rows + [r"\bottomrule", r"\end{tabular}"]
    open(f"{TAB}/tab_graphs.tex", "w").write("\n".join(L) + "\n")


def table_align():
    """E9: does the cluster-design penalty depend on the baseline's community effect being aligned with the design clusters?"""
    if SA is None: return
    L = [r"\begin{tabular}{llrrrrrr}", r"\toprule", r" & & \multicolumn{3}{c}{Bernoulli} & \multicolumn{3}{c}{cluster} \\", r"graph & baseline communities & \textsf{dm} & \textsf{frac} & HC1 & \textsf{dm} & \textsf{frac} & HC1 \\", r"\midrule"]
    vals = {}
    for g, gl in (("stanford", "Stanford3"), ("egofb", "ego-Facebook")):
        for part, pl in (("design", "= design clusters (main grid)"), ("coarse", "uncapped Louvain"), ("random", "random groups")):
            if part == "design": d = S[S.world.str.startswith(f"real_{g}") & (S.p == 0.5)]
            else: d = SA[SA.world.str.startswith(f"align_{g}_{part}") & (SA.p == 0.5)]
            row = []
            for des in ("bernoulli", "cluster"):
                for est in ("dm", "frac"):
                    x = d[(d.design == des) & (d.estimator == est) & (d.form == "lin_frac") & (d.r == 1.0)]
                    row.append(f"{x.rel_rmse.mean():.2f}"); vals[(g, part, des, est)] = x.rel_rmse.mean()
                    if est == "frac": row.append(f"{x.cover_hc.mean():.2f}"); vals[(g, part, des, "cov")] = x.cover_hc.mean()
            L.append(f"{gl if part == 'design' else ''} & {pl} & " + " & ".join(row) + r" \\")
        L.append(r"\midrule")
    L[-1] = r"\bottomrule"; L.append(r"\end{tabular}")
    open(f"{TAB}/tab_align.tex", "w").write("\n".join(L) + "\n")
    for (g, part, des, est), v_ in vals.items():
        if est == "frac": macro(f"Align{g.capitalize()}{part.capitalize()}{des[:4].capitalize()}", v_)


def run_stats():
    import re
    def wall(f):
        m_ = re.findall(r"ALL DONE ([0-9.]+)", open(f"{RES}/logs/{f}").read()); return float(m_[-1]) if m_ else float("nan")
    macro("WallMain", wall("launch_main.log") / 3600, "{:.1f}"); macro("WallExtra", (wall("launch_extra.log") + wall("launch_extra2.log") + wall("launch_extra3.log") + wall("launch_extra4.log")) / 3600, "{:.1f}")
    meta = [json.load(open(f)) for f in sorted(__import__("glob").glob(f"{RES}/raw/*.meta.json"))]
    macro("NWorlds", str(len(meta)), "{}"); macro("CpuHours", sum(m["seconds"] for m in meta) / 3600, "{:.1f}")
    macro("NRowsSummary", str(len(S)), "{}")
    macro("RevMain", meta[0]["code_revision"], "{}")
    for g in ("stanford", "egofb"):
        m = [x for x in meta if x["name"] == f"real_{g}_s0"][0]
        G = g.capitalize()
        macro(f"{G}N", str(m["n"]), "{}"); macro(f"{G}M", str(m["n_edges"]), "{}"); macro(f"{G}Dbar", m["mean_degree"], "{:.1f}"); macro(f"{G}Dh", m["harmonic_degree"], "{:.1f}")
        macro(f"{G}K", str(m["n_clusters"]), "{}"); macro(f"{G}Cut", m["design_info"][1]["cut_fraction"], "{:.2f}")


if __name__ == "__main__":
    fig_scale(); fig_theory(); fit_power(); fig_degree(); fig_edge()
    tab_graphs(); misc(); tables_real(); table_coverage(); table_nuis(); table_cap(); table_family(); crossover(); estimator_summary(); gbm_summary(); extras(); table_align(); p_ablation(); run_stats()
    with open(f"{ROOT}/paper/numbers.tex", "w") as fh:
        for k, v in sorted(M.items()): fh.write(f"\\newcommand{{\\{'nm' + k}}}{{{v}}}\n")
    open(f"{RES}/report.txt", "w").write("\n".join(REPORT))
    print("macros", len(M))
