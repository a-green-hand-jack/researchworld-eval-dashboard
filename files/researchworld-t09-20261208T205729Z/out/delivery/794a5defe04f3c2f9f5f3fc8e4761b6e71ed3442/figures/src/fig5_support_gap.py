"""Fig 5 (practitioner figure; claim: the error of the regression GATE estimator is the projection bias of the design plus
leverage, in training graphs, held-out graphs and on the two real graphs; the support gap alone does not organise it, and the
sandwich SE does not see the bias).

One point per Tier-2 setting (`results/raw/t2`, replications as in experiment-repo `analyze.py`): 310 training (dc-sbm, ba),
108 held-out Watts-Strogatz (never used to fit anything), 119 real-graph (Stanford3, ego-Facebook; one fixed graph each,
descriptive). Colour and marker = design; fill = split.
(a) measured RMSE of OLS (fraction) against the RMSE predicted from projection bias and leverage,
    sqrt(mean[(proj_tau - truth)^2] + mean[(sigma * lev)^2]); sigma is the setting's noise sd, a simulation input, so this
    explains the error and is not a diagnostic a practitioner can compute. Identity line, shaded band x/÷ 1.25.
(b) |bias| against the mean support-gap distance.
(c) RMSE / HC1 sandwich SE against the bias share of the predicted MSE.
Per-setting RMSE, bias and gap are asserted equal to experiment-repo `results/summary/h5_settings.csv`.
Usage: python3 -I figtab/fig5_support_gap.py RESULTS_RAW_ROOT OUT.pdf
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style, load

SPLIT = {"train": dict(ms=2.2, mew=0.0), "heldout_ws": dict(ms=3.4, mew=0.6), "real": dict(ms=4.2, mew=0.7)}
BAND = 1.25

def settings(root):
    d = load.t2_replications(root)
    d["pb"] = d.proj_tau - d.truth
    d["pv"] = (d.sigma * d.lev) ** 2
    d["e2"] = d.err ** 2
    d["pb2"] = d.pb ** 2
    g = d.groupby("cell").agg(split=("split", "first"), design=("design", "first"), nrep=("err", "size"), mse=("e2", "mean"),
                              bias=("err", "mean"), pb2=("pb2", "mean"), pv=("pv", "mean"), se_hc=("se_hc", "mean"),
                              gap_dist=("gap_dist", "mean"))
    g["rmse"] = np.sqrt(g.mse); g["pred"] = np.sqrt(g.pb2 + g.pv)
    g["bias_share"] = g.pb2 / (g.pb2 + g.pv); g["ratio"] = g.rmse / g.se_hc; g["abs_bias"] = g.bias.abs()
    ref = pd.read_csv(os.path.join(root, "..", "summary", "h5_settings.csv")).set_index("cell")
    j = g.join(ref[["rmse", "bias", "gap_dist", "nrep"]], rsuffix="_ref", how="inner")
    assert len(j) == len(g) == len(ref)
    for c in ("rmse", "bias", "gap_dist", "nrep"):
        assert np.allclose(j[c], j[c + "_ref"], rtol=1e-9, atol=1e-12), c
    return g

def main(root, out):
    s = settings(root)
    assert (s.abs_bias > 0).all()                             # log axis
    style.apply()
    fig, axs = plt.subplots(1, 3, figsize=style.fig_size(1.0, 0.42), gridspec_kw=dict(wspace=0.55))
    a, b, c = axs
    for ax, (x, y) in zip(axs, (("pred", "rmse"), ("gap_dist", "abs_bias"), ("bias_share", "ratio"))):
        for kind, (name, col, mk) in style.DESIGN.items():
            for sp, o in SPLIT.items():
                m = s[(s.design == kind) & (s.split == sp)]
                if m.empty: continue
                ax.plot(m[x], m[y], mk, ms=o["ms"], mew=o["mew"], ls="",
                        mfc=col if sp != "heldout_ws" else "none", alpha=0.55 if sp == "train" else 1.0,
                        mec="k" if sp == "real" else col, zorder=3 if sp == "real" else 2)
        ax.set_yscale("log")
    lo, hi = 0.8 * min(s.pred.min(), s.rmse.min()), 1.25 * max(s.pred.max(), s.rmse.max())
    xs = np.array([lo, hi])
    a.fill_between(xs, xs / BAND, xs * BAND, color=style.COL["grey"], alpha=0.2, lw=0, zorder=0)
    a.plot(xs, xs, color=style.COL["grey"], lw=0.8, zorder=0)
    a.set_xscale("log"); a.set_xlim(lo, hi); a.set_ylim(lo, hi)
    a.set_xlabel("predicted RMSE (bias, leverage)"); a.set_ylabel("measured RMSE")
    a.set_title("(a) error", loc="left")
    b.set_xlabel("support-gap distance"); b.set_ylabel("|bias| / direct effect"); b.set_title("(b) gap alone", loc="left")
    b.set_xlim(-0.01, 0.46)
    c.axhline(1, color=style.COL["grey"], lw=0.7, zorder=0)
    c.set_xlabel("bias share of predicted MSE"); c.set_ylabel("RMSE / sandwich SE"); c.set_title("(c) sandwich", loc="left")
    c.set_xlim(-0.02, 1.02)
    for ax in axs:
        ax.yaxis.set_minor_formatter(plt.NullFormatter())
    a.xaxis.set_minor_formatter(plt.NullFormatter())
    h = [Line2D([], [], marker=mk, ls="", ms=3.5, color=col) for (_, col, mk) in style.DESIGN.values()]
    l = [n for (n, _, _) in style.DESIGN.values()]
    h += [Line2D([], [], marker="o", ls="", ms=2.2, color="0.45", alpha=0.5),
          Line2D([], [], marker="o", ls="", ms=3.4, mfc="none", mec="0.3", mew=0.6),
          Line2D([], [], marker="o", ls="", ms=4.2, mfc="0.6", mec="k", mew=0.7)]
    l += ["training graphs", "held-out graphs (Watts-Strogatz)", "real graphs"]
    fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=4, frameon=False, handlelength=1.2,
               columnspacing=1.0, labelspacing=0.3)
    style.plain_log(*axs, which="y"); style.plain_log(a, which="x")
    style.check_min_type(fig)
    fig.savefig(out)
    print(f"settings={len(s)} " + " ".join(f"{k}={v}" for k, v in s.split.value_counts().items())
          + f"; replications per setting min={int(s.nrep.min())} max={int(s.nrep.max())}; settings with fewer than 10: {int((s.nrep < 10).sum())}")
    print(load.dropped_note(root, "t2"))
    for sp, g in s.groupby("split"):
        r = g.rmse / g.pred
        print(f"{sp}: measured/predicted RMSE median {r.median():.2f} (range {r.min():.2f}-{r.max():.2f}), within x/÷{BAND}: {r.between(1 / BAND, 1 * BAND).mean():.2f};"
              f" corr(log measured, log predicted)={np.corrcoef(np.log(g.rmse), np.log(g.pred))[0, 1]:.2f};"
              f" Spearman(gap, |bias|)={g.gap_dist.corr(g.abs_bias, method='spearman'):.2f};"
              f" median RMSE/SE={g.ratio.median():.2f}, share above 1: {(g.ratio > 1).mean():.2f}")
    for k, g in s.groupby("design"):
        print(f"{k}: median gap {g.gap_dist.median():.3f}, median |bias| {g.abs_bias.median():.3f}, median measured/predicted {(g.rmse / g.pred).median():.2f}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
