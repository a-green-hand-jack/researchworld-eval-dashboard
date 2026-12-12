"""F3: measured capacity M and the width edge (three panels).

left   fraction of random-label runs reaching train acc >= 0.99 within budget vs n, per width, with M(d) (P=0.5) and its CI
middle fitted real-label edge d_edge(n) vs capacity-predicted d_mem(n), log-log, y=x line, slope r with CI from summary.json
right  d_edge(n) vs n, log-log, with fitted slope beta and the reference slopes 0.5 and 1 anchored at the same centre
Hollow markers: edge outside the width grid (extrapolated, shown for completeness, not in the claim).
usage: python -I figtab/f3_capacity_edge.py PASS_DIR OUT_PDF   (PASS_DIR holds M.csv, M_runs.csv, edge.csv, summary.json)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
import style

src, out = Path(sys.argv[1]), sys.argv[2]
w = style.apply()
M = pd.read_csv(src / "M.csv"); runs = pd.read_csv(src / "M_runs.csv"); E = pd.read_csv(src / "edge.csv")
S = json.load(open(src / "summary.json"))
fig, ax = plt.subplots(1, 3, figsize=(w, 2.75), gridspec_kw=dict(wspace=0.58))

a = ax[0]
cols = plt.cm.viridis(np.linspace(0.05, 0.9, runs.d_model.nunique()))
for c, (d, g) in zip(cols, runs.groupby("d_model")):
    pf = g.groupby("n_train").fits.agg(["mean", "size"])
    a.plot(pf.index, pf["mean"], "o-", color=c, ms=2.5, lw=0.8, label=f"$d$={d}")
    m = M[M.d_model == d].iloc[0]
    if m.identified:
        a.axvspan(m.M_ci_lo, m.M_ci_hi, color=c, alpha=0.18, lw=0)
a.axhline(0.5, color="0.5", lw=0.5, ls=":")
a.set_xscale("log"); a.set_xticks([400, 800, 1600]); a.set_xticklabels(["400", "800", "1600"]); a.minorticks_off(); a.set_xlabel("random-label pairs $n$"); a.set_ylabel("fraction fitted")
a.set_ylim(-0.05, 1.5); a.set_yticks([0, 0.5, 1])
a.legend(frameon=False, fontsize=7, handlelength=0.8, labelspacing=0.1, borderaxespad=0.1, columnspacing=0.6, handletextpad=0.3, ncol=4, loc="upper center")
a.set_title("random-label capacity", fontsize=7)

def pts(ax_, x, y, lo, hi, inr):
    for sel, mfc in ((inr, "k"), (~inr, "w")):
        if sel.any():
            ax_.errorbar(x[sel], y[sel], yerr=[(y - lo)[sel], (hi - y)[sel]], fmt="o", mfc=mfc, mec="k", ecolor="k", ms=3, lw=0.7, capsize=1)

inr = E.in_grid_range.values
b = ax[1]
# d_mem(n) from the measured M only: smallest grid width whose M reaches n. M is known at identified widths (M_hat);
# at unidentified widths every random-label run fitted at every n run, so M > largest n run (lower bound).
Mw = M.sort_values("d_model").reset_index(drop=True)
Mmax = runs.groupby("d_model").n_train.max()
Mlb = np.where(Mw.identified, Mw.M_hat, Mw.d_model.map(Mmax))
Mlo = np.where(Mw.identified, Mw.M_ci_lo, Mw.d_model.map(Mmax))   # conservative: M is surely >= n at the first width whose interval's lower end reaches n
def dmem_upper(n):
    k = next((i for i in range(len(Mw)) if Mlo[i] >= n), None)
    return Mw.d_model[k] if k is not None else np.nan
def dmem_interval(n):
    k = next((i for i in range(len(Mw)) if Mlb[i] >= n), None)
    if k is None: return np.nan, np.nan, False
    dlo = Mw.d_model[k - 1] if k > 0 else np.nan
    dhi = Mw.d_model[k]
    both = k > 0 and Mw.identified[k] and Mw.identified[k - 1]
    return dlo, dhi, both
rows = []
for n_, de, lo_, hi_, ing in zip(E.n_train, E.d_edge, E.ci_lo, E.ci_hi, inr):
    dlo, dhi, both = dmem_interval(n_)
    if both:
        x = float(np.exp(np.interp(np.log(n_), np.log(Mw.M_hat[[k for k in range(len(Mw)) if Mw.d_model[k] in (dlo, dhi)]]), np.log([dlo, dhi]))))
        rows.append((n_, x, dmem_upper(n_), x, de, lo_, hi_, ing, True))
    elif np.isfinite(dhi):
        rows.append((n_, dlo, dhi, np.nan, de, lo_, hi_, ing, False))
R = pd.DataFrame(rows, columns=["n", "xlo", "xhi", "xc", "y", "ylo", "yhi", "inr", "interp"])
for sel, mfc, ec in ((R.inr, "k", "k"), (~R.inr, "w", "0.45")):
    g = R[sel & R.interp]
    if len(g): b.errorbar(g.xc, g.y, yerr=[g.y - g.ylo, g.yhi - g.y], fmt="o", mfc=mfc, mec=ec, ecolor=ec, ms=3, lw=0.7, capsize=1, zorder=3)
    for _, r_ in g.iterrows():   # bar from the interpolated d_mem to its conservative upper bound
        if r_.xhi > r_.xc: b.plot([r_.xc, r_.xhi], [r_.y, r_.y], "-", color=ec, lw=0.6); b.plot([r_.xhi], [r_.y], marker="|", ms=4, mfc=mfc, mec=ec, ls="", mew=0.9)
    g = R[sel & ~R.interp]
    for _, r_ in g.iterrows():
        b.plot([r_.xlo, r_.xhi], [r_.y, r_.y], "-", color=ec, lw=0.9)
        b.plot([r_.xlo, r_.xhi], [r_.y, r_.y], marker="|", ms=4, mfc=mfc, mec=ec, ls="", mew=0.9)   # bracket ends
        b.plot([r_.xhi] * 2, [r_.ylo, r_.yhi], "-", color=ec, lw=0.6)   # edge CI
lim = [R.xlo.min() * 0.8, max(R.yhi.max(), R.xhi.max()) * 1.2]
xx = np.array(lim)
for k_, ls_ in ((1, "--"), (4, ":"), (0.25, ":")):
    b.plot(xx, k_ * xx, "k", ls=ls_, lw=0.8)
b.set_xscale("log"); b.set_yscale("log"); b.set_xlim(lim[0], 75); b.set_ylim(2, lim[1])
b.set_xticks([10, 20, 40]); b.set_xticklabels(["10", "20", "40"])
for _, r_ in R[R.n == 1404].iterrows():   # the first in-grid bound sits just under the 4x line (ratio 126.86/32 = 3.96; labelled with the ratio)
    b.annotate(f"{r_.y / r_.xhi:.2f}×", (r_.xhi, r_.y), xytext=(3, 0), textcoords="offset points", fontsize=7, va="center", ha="left"); b.minorticks_off()
b.set_xlabel(r"capacity-implied $d_{\rm mem}(n)$"); b.set_ylabel(r"fitted edge $d_{\rm edge}(n)$")
unid = Mw[~Mw.identified & Mw.all_fit_in_grid]
if len(unid):
    b.set_title(rf"edge vs capacity-implied width", fontsize=7)

c = ax[2]
pts(c, E.n_train.values.astype(float), E.d_edge.values, E.ci_lo.values, E.ci_hi.values, inr)
n = np.geomspace(E.n_train.min(), E.n_train.max(), 50)
c.plot(n, np.exp(S["a"] + S["beta_hat"] * np.log(n)), "k-", lw=0.8, label=rf"fit $\beta$={S['beta_hat']:.1f}")
n0 = np.sqrt(E.n_train.min() * E.n_train.max()); d0 = np.exp(S["a"] + S["beta_hat"] * np.log(n0))
for s_, ls in ((0.5, ":"), (1.0, "-.")):
    c.plot(n, d0 * (n / n0) ** s_, color="0.4", ls=ls, lw=0.8, label=rf"slope {s_}")
c.set_xticks([1000, 2000]); c.set_xticklabels(["1000", "2000"]); c.minorticks_off(); c.set_xscale("log"); c.set_yscale("log"); c.set_xlabel("training pairs $n$"); c.set_ylabel(r"$d_{\rm edge}$")
c.set_ylim(2, E.ci_hi.max() * 1.3)
c.legend(frameon=False, fontsize=7, handlelength=1.5, labelspacing=0.1, borderaxespad=0.1, loc="upper left")
c.set_title(rf"edge vs $n$: $\hat\beta$={S['beta_hat']:.1f} [{S['beta_ci'][0]:.1f}, {S['beta_ci'][1]:.1f}]", fontsize=7)
from matplotlib.lines import Line2D
hs = [Line2D([], [], marker="o", mfc="k", mec="k", ls="", ms=3.5, label="edge in the width grid"),
      Line2D([], [], marker="o", mfc="w", mec="0.45", ls="", ms=3.5, label="edge extrapolated"),
      Line2D([], [], marker="|", color="k", ms=6, mew=0.9, label=r"bar: $d_{\rm mem}$ up to its upper bound"),
      Line2D([], [], color="k", ls="--", lw=0.8, label=r"$d_{\rm edge}=d_{\rm mem}$"),
      Line2D([], [], color="k", ls=":", lw=0.8, label=r"$4\times$, $\frac{1}{4}\times$ (pre-registered)")]
fig.legend(handles=hs, loc="lower center", ncol=3, frameon=False, fontsize=7, columnspacing=1.0, handlelength=1.5, labelspacing=0.2, handletextpad=0.4)
fig.subplots_adjust(left=0.08, right=0.99, bottom=0.3, top=0.9)
fig.savefig(out)
json.dump({"source": str(src), "prereg_commit": S.get("prereg_commit"), "n_real_runs": S["n_real_runs"], "n_rand_runs": S["n_rand_runs"]},
          open(Path(out).with_suffix(".log.json"), "w"), indent=1)
