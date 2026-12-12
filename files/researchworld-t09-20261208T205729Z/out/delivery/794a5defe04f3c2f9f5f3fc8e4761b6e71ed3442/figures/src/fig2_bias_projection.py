"""Fig 2 (claim H3: the measured bias of the regression GATE estimator equals the OLS projection bias,
across mechanisms, treated shares p, designs and regimes; for a quadratic response it changes sign near p = 1/2;
it does not shrink with n).

(a) measured vs predicted bias, one point per h3 cell (ols_frac), identity line, 95% t-interval over graph draws.
(b) quadratic response: bias vs p, measured (points) and projection prediction (line), per design.
(c) convex response under Bernoulli: bias vs n for the regression estimator and for the oracle (true feature map), h3n.
Usage: python3 -I figtab/fig2_bias_projection.py RESULTS_ROOT OUT.pdf   (RESULTS_ROOT holds h3/*.csv.gz, h3n/*.csv.gz)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib.pyplot as plt
import style, load

def main(root, out):
    style.apply()
    df = load.load_exp(root, "h3")
    s = load.cell_summary(df, "ols_frac", by=("cell",))
    fig, (a, b, c) = plt.subplots(1, 3, figsize=style.fig_size(1.0, 0.42), gridspec_kw=dict(wspace=0.55))
    lim = np.nanmax(np.abs(np.r_[s.bias, s.proj_bias])) * 1.05
    a.plot([-lim, lim], [-lim, lim], color=style.COL["grey"], lw=0.8, zorder=0)
    # Complete (large) under Graph-cluster under Bernoulli (small), so no design hides another
    size = {"complete": 5.5, "gcr": 4, "bern": 2.5}
    order = sorted(style.DESIGN.items(), key=lambda kv: -size.get(kv[0], 3))
    for kind, (name, col, mk) in order:
        for reg, fill in (("model", True), ("design", False)):
            m = s[(s.kind == kind) & (s.regime == reg)]
            if m.empty: continue
            a.errorbar(m.proj_bias, m.bias, yerr=m.ci, fmt=mk, ms=size.get(kind, 3), lw=0.6, color=col, elinewidth=0.5,
                       mfc=col if fill else "white", label=name if fill else None)
    a.set_xlabel("predicted bias (OLS projection)"); a.set_ylabel("measured bias / direct effect")
    a.set_title("(a) all cells", loc="left"); a.set_xlim(-lim, lim); a.set_ylim(-lim, lim)
    from matplotlib.lines import Line2D
    # one legend below the panels, outside the data: designs by colour and marker, regime by fill
    shown = [k for k in style.DESIGN if (s.kind == k).any()]
    h = [Line2D([], [], marker=style.DESIGN[k][2], ls="", ms=4, color=style.DESIGN[k][1]) for k in shown]
    l = [style.DESIGN[k][0] for k in shown]
    h += [Line2D([], [], marker="o", ls="", ms=4, mfc="k", mec="k"), Line2D([], [], marker="o", ls="", ms=4, mfc="w", mec="k")]
    fig.legend(h, l + ["model-based", "design-based"], frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.03),
               ncol=5, handlelength=1, columnspacing=1.2, handletextpad=0.3)
    q = s[(s.mech == "quad") & (s.regime == "model")]
    for kind, (name, col, mk) in style.DESIGN.items():
        m = q[q.kind == kind].sort_values("p")
        if m.empty: continue
        b.plot(m.p, m.proj_bias, color=col, lw=1)
        b.errorbar(m.p, m.bias, yerr=m.ci, fmt=mk, ms=3, lw=0, elinewidth=0.6, color=col, label=name)
    b.axhline(0, color=style.COL["grey"], lw=0.6)
    b.set_xlabel("treated share $p$"); b.set_ylabel("bias / direct effect")
    b.set_title("(b) quadratic response", loc="left")
    dn = load.load_exp(root, "h3n")
    sf, so = (load.cell_summary(dn[dn.mech == "convex"], e, by=("cell",)) for e in ("ols_frac", "oracle"))
    c.axhline(0, color=style.COL["grey"], lw=0.6)
    for p, ls, mk in ((0.2, "-", "o"), (0.5, "--", "s")):
        for m, col, nm, fill in ((sf, style.COL["fit"], "regression", True), (so, "k", "oracle", False)):
            m = m[m.p == p].sort_values("n")
            c.errorbar(m.n, m.bias, yerr=m.ci, fmt=mk, ls=ls, ms=3, lw=0.8, elinewidth=0.5, color=col,
                       mfc=col if fill else "white", label=nm if p == 0.2 else None)
        pb = sf[sf.p == p].proj_bias.mean()
        c.axhline(pb, color=style.COL["fit"], lw=0.5, ls=":", label="OLS projection" if p == 0.2 else None)
        # treated share named at the right end of its curves (circle, solid: 0.2; square, dashed: 0.5)
        c.text(0.98, pb - 0.04, f"$p={p}$", transform=c.get_yaxis_transform(), va="top", ha="right", color=style.COL["fit"])
    c.set_xscale("log"); c.set_xlabel("units $n$"); c.set_ylabel("bias / direct effect")
    c.set_title("(c) bias vs $n$, convex", loc="left")
    c.set_ylim(-1.35, 0.3)
    c.legend(frameon=False, loc="lower left", handlelength=1.6, borderpad=0, labelspacing=0.2)
    style.plain_log(c, which="x")
    style.check_min_type(fig)
    fig.savefig(out)
    print(f"h3 cells={len(s)} NaN replications={int(s.n_nan.sum())} G={sorted(s.G.unique())} R={sorted(s.R.unique())}")
    print(load.dropped_note(root, "h3")); print(load.dropped_note(root, "h3n", sf.cell))
    ok = np.isfinite(s.bias) & np.isfinite(s.proj_bias)
    sl, ic = np.polyfit(s.proj_bias[ok], s.bias[ok], 1)
    print(f"h3 slope of measured on predicted bias (unweighted OLS over {int(ok.sum())} cells)={sl:.4f}, intercept={ic:.4f}")
    print(f"h3n convex cells shown={len(sf)} of {dn.cell.nunique()} (linear cells are the no-bias control, not drawn) NaN replications={int(sf.n_nan.sum() + so.n_nan.sum())} G={sorted(sf.G.unique())} R={sorted(sf.R.unique())}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
