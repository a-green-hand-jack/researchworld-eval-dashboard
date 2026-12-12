"""Fig. 1 (well-specified model: error vs n and degree, H1) and Fig. 2 (misspecification floor vs n, H2).

Reads results/e1_*.jsonl and results/e3_*.jsonl; writes paper/figs/fig1_wellspec.pdf, paper/figs/fig2_floor.pdf
and the numbers they report into results/summary.json.
"""
import numpy as np
from .common import *

rng = np.random.default_rng(0)


def slope_ci(df, est, xcol):
    """OLS slope of log RMSE on log x (pooled RMSE per x); 95% interval from the delete-one-world jackknife with a t quantile
    (worlds are identified by the seed index, shared across x)."""
    from scipy import stats
    seeds = np.sort(df["seed"].unique())
    xs = np.sort(df[xcol].unique())

    def fit(sel):
        y = []
        for x in xs:
            g = df[(df[xcol] == x) & df["seed"].isin(sel)]
            y.append(np.log(np.sqrt(g["mse"].mean())))
        return np.polyfit(np.log(xs), y, 1)[0]
    s0 = fit(seeds)
    jk = np.array([fit(np.delete(seeds, i)) for i in range(len(seeds))])
    k = len(seeds)
    se = np.sqrt((k - 1) / k * ((jk - jk.mean()) ** 2).sum())
    h = stats.t.ppf(0.975, k - 1) * se
    return s0, np.array([s0 - h, s0 + h])


def fig1():
    df = load("e1")
    df = df[df["estimator"].isin(["dm", "haj_q75", "ols_rho"])]
    dn = df[(df["spec_deg"] == 10) & (df["graph"] == "er") & (df["gseed"] < 200)]  # n-sweep worlds
    dd = df[(df["spec_n"] == 4000) & (df["gseed"] >= 200)]  # degree-sweep worlds
    fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.3), gridspec_kw=dict(wspace=0.4))
    summ = {}
    for a, d, xc, xl in ((ax[0], dn, "spec_n", "number of units $n$ (mean degree 10)"),
                         (ax[1], dd, "spec_deg", "target mean degree (n = 4000)")):
        for est in ("dm", "haj_q75", "ols_rho"):
            lab, col, mk, ls = EST_STYLE[est]
            g = group(d[d["estimator"] == est], [xc], "rmse")
            filled = g["fail_rate"].fillna(0) < 0.05 if "fail_rate" in g else np.ones(len(g), bool)
            a.errorbar(g[xc], g["est"], yerr=[g["est"] - g["lo"], g["hi"] - g["est"]], color=col, marker=mk, ls=ls,
                       mfc="none", label=lab, capsize=1.5, elinewidth=0.6)
            if est == "haj_q75" and "fail_rate" in g:  # fill only markers with <5% undefined estimates
                a.plot(g[xc][filled], g["est"][filled], mk, color=col)
            if est == "ols_rho":
                a.plot(g[xc], g["est"], mk, color=col)
                a.plot(g[xc], g["th_rmse_pred"], "-", color="k", lw=0.8, label="theory (Prop. 1)")
        a.set_xscale("log"); a.set_yscale("log"); a.set_xlabel(xl); a.set_ylabel("RMSE (GATE = 2)")
        a.minorticks_off()
        ticks = sorted(d[xc].unique()); a.set_xticks(ticks); a.set_xticklabels([f"{int(t):,}" for t in ticks], fontsize=6)
        a.set_yticks([0.05, 0.1, 0.2, 0.5, 1]); a.set_yticklabels(["0.05", "0.1", "0.2", "0.5", "1"])
    ax[0].legend(frameon=False, loc="lower left")
    s, ci = slope_ci(dn[dn["estimator"] == "ols_rho"], "ols_rho", "spec_n")
    summ["slope_rmse_vs_n"] = dict(est=s, lo=ci[0], hi=ci[1])
    # relative error of the closed-form variance (theory) vs the Monte-Carlo RMSE, ols_rho, all e1 cells
    o = df[df["estimator"] == "ols_rho"]
    rel = (o["rmse"] / o["th_rmse_pred"] - 1)
    summ["theory_vs_mc_rmse"] = dict(median_abs_rel_err=float(rel.abs().median()), max_abs_rel_err=float(rel.abs().max()),
                                      mean_rel_err=float(rel.mean()), cells=int(len(o)))
    gg = group(o, ["spec_n", "spec_deg"], "rmse")
    gg["rel"] = gg["est"] / gg["th_rmse_pred"] - 1
    summ["theory_vs_mc_pooled_max_abs_rel_err"] = float(gg["rel"].abs().max())
    # simple closed form sigma/(sqrt(p(1-p))) sqrt((1+d_H)/n) (ignores the degree-correlated baseline)
    gd = o.groupby(["spec_n", "spec_deg"]).agg(dh=("harm_deg", "mean"), n=("n", "mean"), r=("rmse", lambda x: np.sqrt((x ** 2).mean())))
    gd["simple"] = np.sqrt(1.0 / 0.25 * (1 + gd["dh"]) / gd["n"])
    summ["simple_formula_rel_err_mean"] = float((gd["r"] / gd["simple"] - 1).mean())
    summ["simple_formula_rel_err_maxabs"] = float((gd["r"] / gd["simple"] - 1).abs().max())
    # degree: slope of log rmse on log(1+d_H) over the degree sweep
    gdd = o[o["gseed"] >= 200].groupby("spec_deg").agg(dh=("harm_deg", "mean"), r=("rmse", lambda x: np.sqrt((x ** 2).mean())))
    summ["slope_rmse_vs_log1pdH"] = float(np.polyfit(np.log(1 + gdd["dh"]), np.log(gdd["r"]), 1)[0])
    # Hajek / DM context
    hj = group(dn[dn["estimator"] == "haj_q75"], ["spec_n"], "rmse")
    summ["haj_q75_rmse_by_n"] = dict(zip(hj["spec_n"].astype(int).astype(str), hj["est"]))
    summ["haj_q75_fail_rate_deg"] = {str(int(k)): float(v) for k, v in dd[dd["estimator"] == "haj_q75"].groupby("spec_deg")["fail_rate"].mean().items()}
    summ["haj_q75_rmse_by_deg"] = {str(int(k)): float(v) for k, v in group(dd[dd["estimator"] == "haj_q75"], ["spec_deg"], "rmse").set_index("spec_deg")["est"].items()}
    summ["ols_rho_rmse_by_deg"] = {str(int(k)): float(v) for k, v in group(dd[dd["estimator"] == "ols_rho"], ["spec_deg"], "rmse").set_index("spec_deg")["est"].items()}
    summ["ols_rho_rmse_by_n"] = {str(int(k)): float(v) for k, v in group(dn[dn["estimator"] == "ols_rho"], ["spec_n"], "rmse").set_index("spec_n")["est"].items()}
    summ["dm_bias_rel"] = float(dn[dn["estimator"] == "dm"]["bias"].mean() / 2.0)
    put_summary("fig1", summ)
    save_fig(fig, "fig1_wellspec.pdf")
    return summ


MECH2 = ["pow2", "sigm", "synergy", "pow05", "count", "twohop", "equil"]
MCOL = dict(pow2=C["blue"], sigm=C["orange"], synergy=C["aqua"], pow05=C["magenta"], count=C["violet"], twohop=C["red"], equil=C["yellow"])
MMK = dict(pow2="o", sigm="s", synergy="^", pow05="D", count="v", twohop="P", equil="X")


def fig2():
    df = add_rel(load("e3"))
    df = df[df["estimator"] == "ols_rho"]
    fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.5), gridspec_kw=dict(wspace=0.35))
    summ = {}
    rows = []
    for m in MECH2:
        d = df[df["mech"] == m]
        g = group(d, ["spec_n"], "rbias")
        ga = d.assign(ab=d["rbias"].abs()).groupby("spec_n")["ab"].mean()
        gr = group(d, ["spec_n"], "rrmse")
        # mean over worlds of |bias|/|GATE| (signed bias is world-independent in sign)
        ax[0].plot(ga.index, ga.values, color=MCOL[m], marker=MMK[m], label=MECH_LABEL[m], mfc="none", ls="-" if m != "equil" else "--")
        if d["th_floor"].notna().any():
            fl = (d["th_floor"].abs() / d["gate"].abs()).mean()
            ax[0].axhline(fl, color=MCOL[m], lw=0.6, ls="--")
        ax[1].plot(gr["spec_n"], gr["est"], color=MCOL[m], marker=MMK[m], mfc="none")
        # H2 test (one-hop mechanisms with a closed-form floor)
        r = dict(mech=m)
        b = d.groupby("spec_n")["bias"].mean()
        r["bias_n1000"], r["bias_n16000"], r["bias_n32000"] = float(b[1000]), float(b[16000]), float(b[32000])
        sd = d.groupby("spec_n")["sd"].apply(lambda x: np.sqrt((x ** 2).mean()))
        r["sd_n1000"], r["sd_n32000"] = float(sd[1000]), float(sd[32000])
        # n*: bias equals the sampling sd; sd ~ c / sqrt(n) fitted on all n
        c = np.exp(np.mean(np.log(sd.values * np.sqrt(sd.index.values.astype(float)))))
        r["n_star"] = float((c / abs(r["bias_n32000"])) ** 2)
        if d["th_floor"].notna().any():
            f = float(d.groupby("spec_n")["th_floor"].mean()[16000])
            r["floor_theory_n16000"] = f
            r["drift_frac"] = abs(r["bias_n16000"] - r["bias_n1000"]) / abs(f)
            r["rel_err_vs_floor"] = abs(r["bias_n16000"] - f) / abs(f)
            r["H2_pass"] = bool(r["drift_frac"] < 0.2 and r["rel_err_vs_floor"] < 0.15)
        rows.append(r)
    ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[1].set_xscale("log"); ax[1].set_yscale("log")
    ax[0].set_xlabel("number of units $n$"); ax[1].set_xlabel("number of units $n$")
    ax[0].set_ylabel("|bias| / GATE"); ax[1].set_ylabel("RMSE / GATE")
    for a in ax:
        a.minorticks_off(); a.set_xticks([1000, 2000, 4000, 8000, 16000, 32000]); a.set_xticklabels(["1k", "2k", "4k", "8k", "16k", "32k"])
        a.set_yticks([0.05, 0.1, 0.2, 0.3]); a.set_yticklabels(["0.05", "0.1", "0.2", "0.3"])
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.06), fontsize=6.5, handlelength=1.5, columnspacing=1.0)
    summ["cells"] = rows
    put_summary("fig2", summ)
    save_fig(fig, "fig2_floor.pdf")
    return summ


if __name__ == "__main__":
    import json
    print(json.dumps(fig1(), indent=1, default=float))
    print(json.dumps(fig2(), indent=1, default=float))
