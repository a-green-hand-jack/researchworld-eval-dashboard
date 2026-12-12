"""Fig. 3 (C2, C3; H1, H2): is the budget set by the claim's z and the information, the same in every design?

Removal, vote unit, pair claims with z >= 2 (data.cases; none censored, counted in the caption).
(a) tau = k*/(z sqrt(N)) against z: raw, it carries the sqrt(N) of the design;  (b) tau / tau_PB (parametric-bootstrap
reference of the same design, family and z bin) with the pre-stated factor-3 band (H1);  (c) kappa = k*/(z sqrt(N_eff,m))
with the factor-2 band (H2);  (d) the same budget under four normalisers: dataset (small) and design (large) median
over the pooled median.  Lines: median in z bins with >= 5 claims; dots: claims.
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from . import style, common, data

H1_FACTOR, H2_FACTOR = 3.0, 2.0  # pre-stated thresholds (PREREG v1, Brief)
NORMS = [("kappa_N", r"$N$ (total)"), ("kappa_nij", r"$n_{ij}$ (direct)"), ("kappa_ntouch", r"$n_i{+}n_j$"),
         ("kappa_Neff", r"$N_{\mathrm{eff,m}}$ (model)")]
ZBINS = (2, 3, 4, 6, 8, 12, 20, 1e9)


def binned(ax, g, col, color, minn=5):
    zb = np.digitize(g.z, ZBINS)
    xs, ys = [], []
    for b in np.unique(zb):
        s = g[zb == b]
        if len(s) >= minn:
            xs.append(s.z.median()); ys.append(s[col].median())
    ax.plot(xs, ys, color=color, lw=1.8, solid_capstyle="round")
    ax.plot(xs, ys, color="white", lw=0.4, alpha=.0)


def main(action="removal"):
    style.apply()
    df = data.cases(action)
    designs = [d for d in data.DESIGNS if d in set(df.design)]
    fig = plt.figure(figsize=(style.TEXT_WIDTH_IN, 5.1))
    gs = GridSpec(2, 2, figure=fig, hspace=0.5, wspace=0.34, left=0.095, right=0.985, top=0.945, bottom=0.12)
    ax = {k: fig.add_subplot(gs[r, c]) for k, (r, c) in dict(a=(0, 0), b=(0, 1), c=(1, 0), d=(1, 1)).items()}
    panels = [("a", "tau", r"$\tau=k^{*}/(z\sqrt{N})$", None), ("b", "tau_over_PB", r"$\tau/\tau_{\mathrm{PB}}$", H1_FACTOR),
              ("c", "kappa_Neff", r"$\kappa=k^{*}/(z\sqrt{N_{\mathrm{eff,m}}})$", H2_FACTOR)]
    for key, col, lab, fac in panels:
        a = ax[key]
        if fac:
            a.axhspan(1 / fac, fac, color="#BBBBBB", alpha=.35, lw=0)
        for d in designs:
            g = df[df.design == d]
            big = len(g) > 200
            a.plot(g.z, g[col], ls="", marker=style.DESIGN_MARKER[d], ms=2 if big else 4, alpha=.18 if big else .85,
                   mfc="none" if not big and d != "crowd" else None, color=style.DESIGN_COLOR[d], rasterized=True)
        for d in designs:
            binned(a, df[df.design == d], col, style.DESIGN_COLOR[d])
        if key != "a":
            a.axhline(1 if key == "b" else df.kappa_Neff.median(), color=style.INK, lw=.7, ls="--")
        a.set_xscale("log"); a.set_yscale("log")
        a.set_xticks([2, 4, 8, 16], ["2", "4", "8", "16"]); a.minorticks_off()
        a.set_xlabel(r"$z$ of the claim", labelpad=1); a.set_ylabel(lab, labelpad=1)
    ax["a"].set_yticks([.05, .1, .2, .5], ["0.05", "0.1", "0.2", "0.5"])
    ax["b"].set_yticks([.3, 1, 3], ["0.3", "1", "3"])
    ax["c"].set_yticks([.5, 1, 2], ["0.5", "1", "2"])
    ax["c"].text(0.02, 0.04, f"band: pooled median $\\times/\\div$ {H2_FACTOR:g}", transform=ax["c"].transAxes, fontsize=style.MIN_FONT_PT)
    ax["b"].text(0.02, 0.04, f"band: $\\times/\\div$ {H1_FACTOR:g}", transform=ax["b"].transAxes, fontsize=style.MIN_FONT_PT)
    # (d): normaliser comparison
    rng = np.random.default_rng(0)  # jitter only
    a = ax["d"]
    a.axvspan(1 / H2_FACTOR, H2_FACTOR, color="#BBBBBB", alpha=.35, lw=0)
    for r, (col, nm) in enumerate(NORMS):
        pooled = df[col].median()
        for ds, g in df.groupby("dataset"):
            d = g.design.iloc[0]
            a.plot(g[col].median() / pooled, r + rng.uniform(-.2, .2), ls="", marker=style.DESIGN_MARKER[d], ms=2.5,
                   alpha=.5, color=style.DESIGN_COLOR[d], mfc="none", rasterized=True)
        for d in designs:
            a.plot(df[df.design == d][col].median() / pooled, r, ls="", marker=style.DESIGN_MARKER[d], ms=6.5,
                   color=style.DESIGN_COLOR[d], mec=style.INK, mew=.6)
    a.axvline(1, color=style.INK, lw=.7, ls="--")
    a.set_xscale("log"); a.set_xticks([.25, .5, 1, 2, 4], ["0.25", "0.5", "1", "2", "4"]); a.minorticks_off()
    a.set_yticks(range(len(NORMS)), [n for _, n in NORMS]); a.invert_yaxis(); a.grid(axis="y", lw=0)
    a.set_xlabel("median of $k^{*}/(z\\sqrt{M})$ over its pooled median\n$M$ = the normaliser named on the row", labelpad=1, linespacing=1.1)
    for k, t in zip("abcd", ["(a)", "(b)", "(c)", "(d)"]):
        ax[k].text(-0.0, 1.04, t, transform=ax[k].transAxes, fontsize=style.MIN_FONT_PT, fontweight="bold", va="bottom")
    common.design_legend(fig, designs, loc="lower center", ncol=len(designs), bbox_to_anchor=(0.5, -0.005), handletextpad=.2, columnspacing=1.2)
    return common.save(fig, "fig3_collapse.pdf")


if __name__ == "__main__":
    print(main())
