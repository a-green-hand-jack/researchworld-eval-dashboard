"""Fig. 7 (e10, H3): the floor as a function of mean degree and treated fraction, observed vs closed-form population limit.

Writes paper/figs/fig7_degree.pdf and numbers in results/summary.json.
"""
import numpy as np
from .common import *
from .fig1_fig2 import MCOL, MMK

MECH7 = ["pow2", "sigm", "pow05", "synergy"]


def fig7():
    df = add_rel(load("e10"))
    summ = {}
    o = df[df["estimator"] == "ols_rho"]
    fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.3), gridspec_kw=dict(wspace=0.35), sharey=True)
    for a, p in zip(ax, (0.2, 0.35)):
        for m in MECH7:
            d = o[(o["mech"] == m) & (o["p"] == p)]
            if len(d) == 0:
                continue
            g = d.assign(ab=d["rbias"].abs()).groupby("spec_deg")
            ob = g["ab"].mean()
            th = d.assign(t=d["th_floor"].abs() / d["gate"].abs()).groupby("spec_deg")["t"].mean()
            a.plot(ob.index, ob.values, color=MCOL[m], marker=MMK[m], mfc="none", label=MECH_LABEL[m])
            a.plot(th.index, th.values, color=MCOL[m], lw=0.7, ls="--")
        a.set_xscale("log"); a.set_xlabel("target mean degree ($n=4000$)"); a.set_title(f"$p={p}$", fontsize=7)
        a.minorticks_off(); a.set_xticks([3, 5, 10, 20, 40, 80]); a.set_xticklabels(["3", "5", "10", "20", "40", "80"])
    ax[0].set_ylabel("|bias| / GATE")
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=6.5, handlelength=1.5, columnspacing=1.0)
    save_fig(fig, "fig7_degree.pdf")
    # numbers: observed |rbias| by degree for each (mech, p); ratio observed / predicted floor; sign agreement
    t = {}
    for (m, p, dg), d in o.groupby(["mech", "p", "spec_deg"]):
        t[f"{m}|{p}|{int(dg)}"] = dict(abs_rbias=float(d["rbias"].abs().mean()),
                                      pred_abs_rbias=float((d["th_floor"].abs() / d["gate"].abs()).mean()),
                                      rrmse=float(np.sqrt((d["mse"] / d["gate"].abs() ** 2).mean())), worlds=int(len(d)))
    summ["by_cell"] = t
    ratio = (o["bias"] / o["th_floor"].where(o["th_floor"].abs() > 1e-9))
    summ["obs_over_pred_floor_median"] = float(ratio.median())
    summ["obs_over_pred_floor_q05_q95"] = [float(ratio.quantile(0.05)), float(ratio.quantile(0.95))]
    # monotone in degree? Spearman of |rbias| vs degree, per (mech, p), nonlinear one-hop mechanisms
    from scipy.stats import spearmanr
    sp = {}
    for (m, p), d in o.groupby(["mech", "p"]):
        gg = d.assign(ab=d["rbias"].abs()).groupby("spec_deg")["ab"].mean()
        sp[f"{m}|{p}"] = float(spearmanr(gg.index, gg.values)[0]) if len(gg) > 2 else None
    summ["spearman_absbias_vs_degree"] = sp
    put_summary("fig7", summ)
    return summ


if __name__ == "__main__":
    import json
    print(json.dumps(fig7(), indent=1, default=float)[:4000])
