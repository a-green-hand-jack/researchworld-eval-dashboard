"""Fig. 4 (C2b): OLS coefficients and quantiles, width ratio and coverage vs n at N/n = 10 (E8), with the E1b population ceiling.
Columns: OLS census_education, OLS census_income (f+X; calibrator columns (a) f only and (b) (f,X); reference = ppipp_coord, the
strongest shipped OLS baseline), quantiles gene_expression and census_income (f; reference = PPI++ mean rule on 1{Y<=theta}).
OLS markers: median over the coefficients, bar = min..max; open = at least one coefficient's coverage MC interval excludes 0.95.
Quantile markers: one marker per tau; open = that cell's MC interval excludes 0.95. Faded = finite-population demonstration (fp_demo),
shown, not ranked. Quantile atom rows (atom_flag) are never drawn (appendix table).
Reads code/results/coverage_secondary.csv; writes fig4_other.pdf. Panels without complete data raise instead of being drawn."""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style as S

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "code", "results")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "fig4_other.pdf")
RS = [(10, "-", 1.0), (1, "--", 0.55)]   # N/n: linestyle, alpha (N/n = 10 solid, N/n = 1 dashed and lighter)
d = pd.read_csv(os.path.join(res, "coverage_secondary.csv"))
d = d[d.interval_type.isin(["wald", "inversion"])]
d = d.drop_duplicates(["dataset", "estimand", "method", "n", "N"])
d = d[~d.atom_flag.fillna(False).astype(bool)]
NS = [100, 300, 1000]
DRAFT = os.environ.get("FIG4_DRAFT") == "1"   # draft only: leave panels without data empty (never delivered)

OLS_M = ["linear_f_xfit", "isotonic_f_xfit", "gbm_fx_xfit"]   # linear_fx_xfit sits between them; in the appendix grid
PANELS = [("ols", "census_education", "OLS,\ncensus education"), ("ols", "census_income", "OLS,\ncensus income"),
          ("q", "gene_expression", "quantiles,\ngene expression"), ("q", "census_income", "quantiles,\ncensus income")]
TAUS = [(0.25, "o"), (0.5, "s"), (0.75, "^")]   # tau markers (quantile columns)
ISO, PP = S.look("isotonic_xfit"), S.look("ppipp")

def marks(ax, x, y, mk, color, ok, fp, a=1.0, ms=3.6):
    for sel, filled, al in ((ok, True, a), (~ok & ~fp, False, a), (fp, True, 0.3 * a)):
        if sel.any():
            ax.plot(np.asarray(x)[sel], np.asarray(y)[sel], mk, ms=ms, mfc=color if filled else "white", mec=color, mew=0.9, alpha=al, zorder=3)


def draw(top, bot, n, y, cov, ok, fp, ceil, color, mk, ls, al, lo=None, hi=None):
    top.plot(n, y, ls=ls, color=color, lw=0.9, alpha=al, zorder=2)
    if lo is not None:
        top.errorbar(n, y, yerr=[np.asarray(y) - lo, hi - np.asarray(y)], fmt="none", ecolor=color, elinewidth=0.6, alpha=al, zorder=2)
    marks(top, n, y, mk, color, ok, fp, al)
    top.plot(n, ceil, "_", ms=6, mew=1.0, color="#222222", alpha=al, zorder=4)
    bot.plot(n, cov, ls=ls, color=color, lw=0.9, alpha=al, zorder=2)
    marks(bot, n, cov, mk, color, ok, fp, al)

fig, ax = plt.subplots(2, 4, figsize=S.apply(S.TEXT_WIDTH - 18 / 72, ratio=0.585), sharex=True, sharey=False,
                       gridspec_kw=dict(hspace=0.12, wspace=0.10))
# top row shares one scale; bottom row: the two OLS panels share one scale and the two quantile panels a zoomed one (the baseline's
# over-coverage, 0.95-0.965, is invisible on the OLS scale that must reach 0.87)
for j in (1, 2, 3): ax[0, j].sharey(ax[0, 0]); ax[0, j].tick_params(labelleft=False)
ax[1, 1].sharey(ax[1, 0]); ax[1, 1].tick_params(labelleft=False); ax[1, 3].sharey(ax[1, 2]); ax[1, 3].tick_params(labelleft=False)
ax[1, 2].tick_params(labelleft=False); ax[1, 3].yaxis.tick_right(); ax[1, 3].tick_params(labelleft=False, labelright=True); ax[1, 3].yaxis.set_label_position("right")
for j, (kind, ds, title) in enumerate(PANELS):
    top, bot = ax[0, j], ax[1, j]
    S.ratio_axis_decor(top); S.nominal_decor(bot)
    if kind == "ols":
        g = d[(d.dataset == ds) & d.estimand.str.startswith("ols_coef")]
        if g.empty: raise SystemExit(f"no E8 OLS rows for {ds}")
        for r, ls, al in RS:
            for m in OLS_M:
                k = S.look(m); rows = []
                for n in NS:
                    gn = g[(g.method == m) & (g.n == n) & (g.N_over_n == r)]
                    if gn.empty: continue
                    w = gn.width_ratio_vs_ppipp_coord
                    rows.append((n, w.median(), w.min(), w.max(), gn.coverage.min(), S.covers(gn.coverage_lo, gn.coverage_hi).all(),
                                 bool(gn.fp_demo.fillna(False).all()), gn.ceiling_width_ratio.median()))
                if not rows: continue
                q = pd.DataFrame(rows, columns="n med lo hi cmin ok fp ceil".split())
                draw(top, bot, q.n, q.med, q.cmin, q.ok.values & ~q.fp.values, q.fp.values, q.ceil, k["color"], k["marker"], ls, al, q.lo, q.hi)
            for m, kk in (("ppipp_coord", "-."),):
                rr = g[(g.method == m) & (g.N_over_n == r)].groupby("n").coverage.min().reindex(NS).dropna()
                bot.plot(rr.index, rr.values, ls=kk, color=S.look(m)["color"], lw=0.7, alpha=0.8 * al, zorder=1)
    else:
        g = d[(d.dataset == ds) & d.estimand.str.startswith("quantile_")]
        if g.empty and not DRAFT: raise SystemExit(f"no E8 quantile rows for {ds}")
        for r, ls, al in RS:
            for tau, mk in TAUS:
                gt = g[(g.estimand == f"quantile_{tau:g}") & (g.N_over_n == r)]
                iso = gt[gt.method == "isotonic_xfit"].sort_values("n"); pp = gt[gt.method == "ppipp"].sort_values("n")
                if iso.empty: continue
                fp = iso.fp_demo.fillna(False).values.astype(bool)
                ok = S.covers(iso.coverage_lo, iso.coverage_hi).values & ~fp
                draw(top, bot, iso.n.values, iso.width_ratio_vs_ppipp.values, iso.coverage.values, ok, fp, iso.ceiling_width_ratio.values,
                     ISO["color"], mk, ls, al)
                bot.plot(pp.n, pp.coverage, ls="-.", color=PP["color"], lw=0.7, alpha=0.8 * al, zorder=1)
    top.set_xscale("log"); bot.set_xscale("log")
    top.set_title(title, pad=3, fontsize=S.MIN_FONT_PT)
    bot.set_xlabel("labeled $n$")
    bot.set_xticks([100, 1000]); bot.set_xticklabels(["$10^2$", "$10^3$"]); bot.set_xlim(70, 1500); bot.minorticks_off()
    top.tick_params(labelbottom=False)
ax[0, 0].set_ylim(0.6, 1.2); ax[1, 0].set_ylim(0.78, 1.0); ax[1, 2].set_ylim(0.93, 0.97)
ax[0, 0].set_ylabel("width ratio vs PPI++"); ax[1, 0].set_ylabel("coverage (nominal 0.95)"); ax[1, 3].set_ylabel("coverage (zoomed scale)")
h = [Line2D([], [], marker=S.look(m)["marker"], color=S.look(m)["color"], ms=4, lw=0.9, label=S.look(m)["label"]) for m in OLS_M]
h += [Line2D([], [], marker="o", color=ISO["color"], ms=4, lw=0.9, label="Isotonic $f$, quantiles ($\\tau$=.25, .5, .75: o, s, ^)"),
      Line2D([], [], color=PP["color"], ls="-.", lw=0.9, label="PPI++ coverage (reference; both estimands)"),
      Line2D([], [], marker="_", ls="", color="#222222", ms=6, label="E1b ceiling, same cell"),
      Line2D([], [], color="#444444", ls="-", lw=0.9, label="$N/n=10$"), Line2D([], [], color="#444444", ls="--", lw=0.9, alpha=0.55, label="$N/n=1$"),
      Line2D([], [], marker="o", ls="", color="#444444", alpha=0.3, ms=4, label="finite-pop. demo (not ranked)")]
fig.legend(handles=h, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.26), columnspacing=2.3, handletextpad=0.4)
S.check_min_font(fig)
fig.savefig(out)
print("wrote", out)
