"""All paper figures from the result files (E1..E5). Output: figures/fig_*.pdf (ICLR text width 5.5in; fonts >= 6.5pt)."""
import os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import load, RES
from stats import cens_median

FIG = os.path.join(RES, "..", "figures"); TAB = os.path.join(RES, "tables")
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.size": 7.5, "axes.titlesize": 7.5, "axes.labelsize": 7.5, "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.1, "pdf.fonttype": 42})
P = 53
from matplotlib.ticker import NullFormatter

def logx(a, ticks):
    a.set_xscale('log'); a.set_xticks(ticks); a.set_xticklabels(ticks); a.xaxis.set_minor_formatter(NullFormatter()); a.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())

def band(ax, g, col, color, label=None, log=True):
    """median (line) and inter-quartile range (band) across runs for each width; runs that did not reach the event
    (NaN) are counted as +inf, so a point is drawn only if the median is finite and the band end is drawn only if the quartile is finite."""
    ds = sorted(g.d.unique()); med, lo, hi = [], [], []
    for d in ds:
        v = g[g.d == d][col].values.astype(float)
        v = np.where(np.isnan(v), np.inf, v)
        q = np.quantile(v, [.25, .5, .75])
        q = np.where(np.isfinite(q), q, np.nan)
        lo.append(q[0]); med.append(q[1]); hi.append(q[2])
    ds_, med, lo, hi = np.array(ds), np.array(med), np.array(lo), np.array(hi)
    ok = np.isfinite(med)
    ax.plot(ds_[ok], med[ok], "-o", ms=2.5, color=color, label=label)
    ok2 = ok & np.isfinite(lo) & np.isfinite(hi)
    ax.fill_between(ds_[ok2], lo[ok2], hi[ok2], color=color, alpha=.15, lw=0)

# ======================================================================= Fig 1: width x data map (E1, pooled with E5 where available)
e1 = load("e1_width_data")
pooled_path = os.path.join(TAB, "e5_pooled_runs.csv")
pooled = pd.read_csv(pooled_path) if os.path.exists(pooled_path) else None
fig, ax = plt.subplots(2, 2, figsize=(5.5, 3.9))
cells = pd.read_csv(os.path.join(TAB, "e1_cells.csv"))
EXPECT_D = [8, 12, 16, 24, 32, 48, 64, 96, 128, 256]; fr = sorted(e1.n_train.unique())
H = np.full((len(EXPECT_D), len(fr)), np.nan)
for i, d in enumerate(EXPECT_D):
    for j, n in enumerate(fr):
        H[i, j] = cells[(cells.d == d) & (cells.n_train == n)].gen_rate.iloc[0]
a = ax[0, 0]
a.imshow(H, origin="lower", aspect="auto", cmap="Greys", vmin=0, vmax=1)
a.set_xticks(range(len(fr))); a.set_xticklabels([f"{n/P**2:.2f}" for n in fr]); a.set_yticks(range(len(EXPECT_D))); a.set_yticklabels(EXPECT_D)
a.set_xlabel("train fraction $f$"); a.set_ylabel("width $d$"); a.set_title("(a) seeds generalizing (of 4)")
for i in range(H.shape[0]):
    for j in range(H.shape[1]):
        a.text(j, i, f"{int(round(H[i,j]*4))}", ha="center", va="center", fontsize=7, color="w" if H[i, j] > .5 else "k")
a.spines["top"].set_visible(True); a.spines["right"].set_visible(True)
cols = dict(zip(fr, plt.cm.viridis(np.linspace(0, .95, len(fr)))))
a = ax[0, 1]
for n in fr:
    g = e1[e1.n_train == n]; med = g.groupby("d").T_train.apply(lambda s: np.median(np.where(s.isna(), np.inf, s)))
    med = med.where(np.isfinite(med))
    a.plot(med.index, med.values, "-o", ms=2, color=cols[n], label=f"{n/P**2:.2f}")
dd = np.array([24, 256]); a.plot(dd, 330 * (dd / 24.0) ** -0.9, "k--", lw=.7); a.text(30, 110, "slope $-0.9$", fontsize=7)
logx(a, [8, 16, 32, 64, 128, 256]); a.set_yscale("log"); a.set_xlabel("width $d$"); a.set_ylabel("$T_\\mathrm{train}$ (steps)"); a.set_title("(b) $T_\\mathrm{train}$, median")
a.legend(title="$f$", ncol=2, title_fontsize=7, loc="upper right")
src = pooled.assign(frac=lambda x: x.n_train / P**2) if pooled is not None else None
for k, (col, ttl, yl) in enumerate([("T_val", "(c) $T_\\mathrm{val}$, median and IQR", "$T_\\mathrm{val}$ (steps)"), ("logratio", "(d) delay ratio $\\rho$", "$\\rho=\\log_{10}(T_\\mathrm{val}/T_\\mathrm{train})$")]):
    a = ax[1, k]
    for n in [1123, 1404, 1685, 1966]:
        if n == 1123 or pooled is None: g = e1[e1.n_train == n]
        else: g = pooled[pooled.n_train == n]
        g = g[g.d >= 24] if n != 1123 else g[g.d >= 16]
        band(a, g, col, cols[n], label=f"{n/P**2:.2f}")
    logx(a, [32, 64, 128, 256]); a.set_xlabel("width $d$"); a.set_ylabel(yl); a.set_title(ttl)
    if col == "T_val": a.set_yscale("log")
ax[1, 0].legend(title="$f$", ncol=2, title_fontsize=7, loc="lower left")
plt.tight_layout(); plt.savefig(os.path.join(FIG, "fig_width.pdf")); plt.close()

# ======================================================================= Fig 2: lr / wd scaling (E2)
e2 = load("e2_lr_wd")
DS = [32, 64, 128, 256]
def series(kind):
    out = {}
    for d in DS:
        lr, wd = {"const": (1e-3, 1.0), "lr/d": (1e-3 * 64 / d, 1.0), "lr/d, wd*d": (1e-3 * 64 / d, d / 64)}[kind]
        out[d] = e2[(e2.d == d) & np.isclose(e2.lr, lr) & np.isclose(e2.wd, wd)]
    return out
fig, ax = plt.subplots(1, 3, figsize=(5.5, 1.9))
lab = {"const": "$\\eta{=}10^{-3},\\lambda{=}1$", "lr/d": "$\\eta{=}10^{-3}\\cdot64/d,\\ \\lambda{=}1$", "lr/d, wd*d": "$\\eta{=}10^{-3}\\cdot64/d,\\ \\lambda{=}d/64$"}
for k, (col, ttl) in enumerate([("T_train", "(a) $T_\\mathrm{train}$"), ("T_val", "(b) $T_\\mathrm{val}$"), ("logratio", "(c) $\\rho$")]):
    for kind, c in zip(lab, ["C0", "C1", "C2"]):
        s = series(kind)
        for j, d in enumerate(DS):
            v = s[d][col].dropna().values; ax[k].scatter([d * (1 + 0.04 * (list(lab).index(kind) - 1))] * len(v), v, s=5, color=c, alpha=.4, lw=0)
        ax[k].plot(DS, [np.nanmedian(s[d][col]) for d in DS], "-o", ms=2.5, color=c, label=lab[kind])
    logx(ax[k], DS); ax[k].set_xlabel("width $d$"); ax[k].set_title(ttl)
    if col != "logratio": ax[k].set_yscale("log")
h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, loc="upper center", ncol=3, fontsize=6.5, frameon=False)
plt.tight_layout(rect=(0, 0, 1, 0.88)); plt.savefig(os.path.join(FIG, "fig_scaling.pdf")); plt.close()

# ======================================================================= Fig 3: random-label capacity vs true labels (E3)
rates = pd.read_csv(os.path.join(TAB, "e3_fit_rates.csv")); br = pd.read_csv(os.path.join(TAB, "e3_brackets.csv"))
fig, ax = plt.subplots(1, 2, figsize=(5.5, 2.0))
for d, c in zip([8, 12, 16, 24], plt.cm.viridis(np.linspace(0, .9, 4))):
    g = rates[(rates.kind == "random") & (rates.d == d)].sort_values("n_train"); ax[0].plot(g.n_train, g.fit_rate, "-o", ms=2.5, color=c, label=f"$d{{=}}{d}$")
    g = rates[(rates.kind == "true") & (rates.d == d)].sort_values("n_train"); ax[0].plot(g.n_train, g.fit_rate, "--s", ms=2.5, color=c, alpha=.8)
ax[0].set_xlabel("training pairs $n$"); ax[0].set_ylabel("seeds reaching 99% train acc"); ax[0].set_title("(a) solid: random labels, dashed: true labels")
h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, loc="upper left", ncol=4, fontsize=7, frameon=False, bbox_to_anchor=(0.05, 1.0))
for kind, col, off in [("random", "C3", 0.96), ("true", "C0", 1.04)]:
    for _, b in br[br.kind == kind].iterrows():
        hi = b.N_hi if np.isfinite(b.N_hi) else 3e4; lo = b.N_lo if b.N_lo > 0 else 1.2e3
        ax[1].plot([b.n_train * off] * 2, [lo, hi], color=col, lw=4, alpha=.6, solid_capstyle="butt", label=(kind + " labels") if b.n_train == 702 else None)
        if not np.isfinite(b.N_hi): ax[1].annotate("", xy=(b.n_train * off, 3.6e4), xytext=(b.n_train * off, 2.2e4), arrowprops=dict(arrowstyle="->", color=col, lw=.8))
ax[1].set_yscale("log"); ax[1].set_xlabel("training pairs $n$"); ax[1].set_ylabel("parameters $N$ at 50% fit rate"); logx(ax[1], [702, 1123, 1404, 1966]); ax[1].set_xlim(600, 2300); ax[1].set_title("(b) bracket of the fit boundary"); ax[1].legend(loc="upper left", fontsize=6.5)
plt.tight_layout(rect=(0, 0, 1, 0.9)); plt.savefig(os.path.join(FIG, "fig_capacity.pdf")); plt.close()
print("figures written")
