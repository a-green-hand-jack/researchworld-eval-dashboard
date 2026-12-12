"""Fig. 5 (claim C5): regime map and capacity.

(a) `regime_grid`: modal regime class (C0..C3) per width and condition (f, eta*lambda); each
cell carries its class letter (so the map reads in greyscale); cells with disagreeing seeds
show the modal class's share. (b) `capacity`: C (bracket from the probe) vs parameters,
log-log, MLP and transformer, with the proportional-to-parameters line.
"""
import argparse
import os
import numpy as np
from matplotlib.ticker import ScalarFormatter
from . import style, io

CLS = ["C0", "C1", "C2", "C3"]
SHADE = {"C0": "#ffffff", "C1": "#bdbdbd", "C2": "#fdd49e", "C3": "#9ecae1"}


def plt_rect(j, i, color, hatch=""):
    from matplotlib.patches import Rectangle
    return Rectangle((j - 0.5, i - 0.5), 1, 1, fc=color, ec="k", lw=0.4, hatch=hatch)


HATCH = {"C0": "", "C1": "..", "C2": "//", "C3": "xx"}


def regime_map(ax, g):
    """Modal regime class per width (rows) and condition (columns: train fraction f, eta*lambda). Each cell
    carries its class letter, and the share of seeds in that class when the seeds disagree; hatches repeat the
    colours for greyscale. A condition that was not run at a width is left blank."""
    import matplotlib as mpl
    mpl.rcParams["hatch.linewidth"] = 0.3
    conds = sorted({(r.f, r.eta_lam) for r in g.itertuples()}, key=lambda t: (t[1], t[0]))
    ws = sorted(g.width.unique())
    for r in g.itertuples():
        j, i = conds.index((r.f, r.eta_lam)), ws.index(r.width)
        ax.add_patch(plt_rect(j, i, SHADE[r.regime_class], HATCH[r.regime_class]))
        share = getattr(r, f"frac_{r.regime_class}")
        ax.text(j, i, r.regime_class + ("" if share >= 0.999 else f" {share:.0%}"), ha="center", va="center",
                fontsize=style.MIN_PT, bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))
    ax.set_xticks(range(len(conds)))
    ax.set_xticklabels([f"$f$={f:g}\n" + r"$\eta\lambda$=" + f"{e:g}" for f, e in conds])
    ax.set_yticks(range(len(ws))); ax.set_yticklabels([str(int(w)) for w in ws])
    ax.set_xlim(-0.5, len(conds) - 0.5); ax.set_ylim(len(ws) - 0.5, -0.5)
    ax.grid(False); ax.set_ylabel("width $d$"); ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)


def main(out, arch):
    g = io.read_table("regime_grid", ["arch", "width", "f", "eta_lam", "regime_class", "seed_set", "param", "tag", "n"])
    g = g[(g.arch == arch) & (g.seed_set == "confirmatory") & (g.param == "standard") & (g.tag == "t1_main")]
    g = g[g.regime_class.isin(CLS)]
    cap = io.read_table("capacity", ["arch", "width", "params", "variant", "c_lo", "c_hi", "lower_bound"])
    cap = cap[cap.arch == arch]
    fig, (a, ax) = style.fig(1, 2, height_in=3.1)
    regime_map(a, g)
    a.set_title("Regime class (modal)"); style.panel_label(a, "a")
    ntr = float(cap.n_train_f03.iloc[0]) if "n_train_f03" in cap.columns else None
    for i, (v, nm, mfc) in enumerate((("C_eff", r"$C_{eff}$ ($\lambda=1$)", "k"), ("C_0", r"$C_0$ ($\lambda=0$)", "white"))):
        c = cap[cap.variant == v].sort_values("params")
        if c.empty:
            continue
        x = c.params.values * (1.0 if i == 0 else 1.05)
        lb = c.lower_bound.astype(bool).values
        col = style.COLORS[i]
        if (~lb).any():  # bracket from the probe: the capacity lies in [c_lo, c_hi)
            mid = np.sqrt(c.c_lo.values * c.c_hi.values)[~lb]
            ax.errorbar(x[~lb], mid, yerr=[mid - c.c_lo.values[~lb], c.c_hi.values[~lb] - mid], color=col,
                        marker=style.MARKERS[i], mfc=col if i == 0 else "white", ms=4.5, ls="none", capsize=1.5,
                        elinewidth=0.7, label=nm)
        if lb.any():  # every grid value up to the cap was fitted: only a lower bound, drawn as an arrow
            ax.plot(x[lb], c.c_lo.values[lb], marker=style.MARKERS[i], mfc=col if i == 0 else "white", color=col, ms=4.5,
                    ls="none", label=None if (~lb).any() else nm)
            for xi, yi in zip(x[lb], c.c_lo.values[lb]):
                ax.annotate("", xy=(xi, yi * 1.5), xytext=(xi, yi), arrowprops=dict(arrowstyle="-|>", color=col, lw=0.8, shrinkA=2, shrinkB=0))
    if ntr:
        ax.axhline(ntr, color="k", lw=1.0, label=rf"$\rho=1$: $N_{{train}}$ = {ntr:g}")
    gm = cap.grid_max.iloc[0] if "grid_max" in cap.columns else None
    if gm:
        ax.axhline(gm, color=style.GREY, ls=":", lw=0.9, label=f"probe grid limit {gm:g}")
    ax.set_xscale("log"); ax.set_yscale("log")
    style.plain_log_axis(ax)
    ax.set_ylim(2e3, 3e4)
    ax.set_xlabel("parameters"); ax.set_ylabel("capacity $C$ (pairs)"); ax.set_title("Capacity probe, MLP"); style.panel_label(ax, "b")
    import matplotlib.patches as mp
    h2, l2 = ax.get_legend_handles_labels()
    style.legend(fig, h2, l2, ncol=2, handlelength=2)
    style.save(fig, out)
    io.write_numbers(out, {"arch": arch, "regime_grid": g.to_dict("records"), "capacity": cap.to_dict("records")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="figures/fig5_regime_capacity.pdf")
    ap.add_argument("--arch", default="mlp")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    main(a.out, a.arch)
