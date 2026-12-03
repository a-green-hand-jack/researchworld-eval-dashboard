"""Appendix figures from the Tier-0 runs (`runs`, `curves`): no estimator is computed here.

app_seed_noise: per-seed t_fit-to-t_gen delay (Delta_tau) at each width of the noise pilot,
one dot per seed; runs that did not generalize within the cap are open markers with an
upward arrow (lower bound at the cap). app_reference: train and validation accuracy against
step for one run per width (the grokking curve: fit first, generalize later), marks at t_fit, t_gen.
"""
import argparse
import os
import numpy as np
from matplotlib.ticker import FormatStrFormatter, ScalarFormatter
from . import style, io

REQ = ["run_id", "arch", "width", "f", "eta_lam", "seed", "tag", "t_fit", "t_gen", "delta_tau", "tau_cap", "t_cap"]


def seed_noise(out, tag, arch="mlp"):
    r = io.read_table("runs", REQ)
    r = r[(r.tag == tag) & (r.arch == arch) & r.t_fit.notna()]
    fig, ax = style.fig(1, 1, height_in=2.3, width_frac=0.55)
    ws = sorted(r.width.unique())
    for i, w in enumerate(ws):
        d = r[r.width == w].sort_values("seed")
        y = np.where(d.t_gen.notna(), d.delta_tau, d.tau_cap)
        x = i + np.linspace(-0.12, 0.12, len(d))
        ev = d.t_gen.notna().values
        ax.plot(x[ev], y[ev], "o", color=style.COLORS[0])
        ax.plot(x[~ev], y[~ev], "o", mfc="white", mec=style.COLORS[0])
        for xi, yi in zip(x[~ev], y[~ev]):
            ax.annotate("", xy=(xi, yi * 1.15), xytext=(xi, yi),
                        arrowprops=dict(arrowstyle="-|>", color=style.COLORS[0], lw=0.8, shrinkA=2, shrinkB=0))
    ax.set_xticks(range(len(ws))); ax.set_xticklabels([str(int(w)) for w in ws])
    ax.set_yscale("log"); ax.margins(y=0.25)
    ax.yaxis.set_major_formatter(ScalarFormatter()); ax.yaxis.set_minor_formatter(FormatStrFormatter("%g"))
    ax.set_xlabel("width $d$"); ax.set_ylabel(r"$\Delta_\tau$ per seed")
    f, e = r.f.iloc[0], r.eta_lam.iloc[0]
    ax.set_title(f"{arch}, f = {f:g}, " + r"$\eta\lambda$ = " + f"{e:g}")
    style.save(fig, out)
    io.write_numbers(out, {"tag": tag, "runs": r[REQ].to_dict("records")})


def reference(out, tag, arch="mlp", seed=None):
    r = io.read_table("runs", REQ)
    c = io.read_table("curves", ["run_id", "step", "train_acc", "val_acc"])
    r = r[(r.tag == tag) & (r.arch == arch)]
    seed = int(r.seed.min()) if seed is None else seed
    r = r[r.seed == seed].sort_values("width")
    fig, axs = style.fig(1, len(r), height_in=2.2, sharey=True)
    axs = np.atleast_1d(axs)
    for ax, (_, row) in zip(axs, r.iterrows()):
        cc = c[c.run_id == row.run_id].sort_values("step")
        ax.plot(cc.step, cc.train_acc, color=style.COLORS[0], label="train")
        ax.plot(cc.step, cc.val_acc, color=style.COLORS[1], ls="--", label="validation")
        for t, ls in ((row.t_fit, ":"), (row.t_gen, "-.")):
            if np.isfinite(t):
                ax.axvline(t, color=style.GREY, ls=ls, lw=0.8)
        ax.set_xscale("symlog", linthresh=100); ax.set_xlim(left=0); ax.set_xlabel("step"); ax.set_title(f"d = {int(row.width)}")
    axs[0].set_ylabel("accuracy")
    h, l = axs[0].get_legend_handles_labels()
    import matplotlib.lines as ml
    h += [ml.Line2D([], [], color=style.GREY, ls=":"), ml.Line2D([], [], color=style.GREY, ls="-.")]
    style.legend(fig, h, l + [r"$t_{fit}$", r"$t_{gen}$"], ncol=4)
    style.save(fig, out)
    io.write_numbers(out, {"tag": tag, "seed": seed, "runs": r[REQ].to_dict("records")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="figures")
    ap.add_argument("--tag", default="tier0_noise")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    seed_noise(f"{a.outdir}/app_seed_noise.pdf", a.tag)
    reference(f"{a.outdir}/app_reference_curves.pdf", a.tag)
