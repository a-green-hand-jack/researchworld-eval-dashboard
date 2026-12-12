"""Fig. 6 (C5): held-out AUC of data-computable diagnostics for two targets, against trivial predictors
(mean degree, p) and the estimator's own SE; chance = 0.5.
Top row: fraction map, 7 predictor sets, held-out mechanism and held-out graph. Bottom row: every feature map,
three predictor sets, held-out mechanism. Left column target: a failed replicate (|error| > 0.25);
right column: a bias-driven cell (|cell bias| > 0.15, the cell's mean error over its replicates).
usage: fig6.py OUT.pdf"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style, data

style.apply()
out = sys.argv[1] if len(sys.argv) > 1 else "out/fig6_diagnostic.pdf"
a = data.read("summary_c5_auc")
bm = data.read("summary_c5_auc_by_map")
need = ["target", "thr", "scheme", "predictors", "auc", "auc_lo", "auc_hi", "n"]
for d in (a, bm):
    miss = [k for k in need if k not in d.columns]
    assert not miss, f"fig6: missing columns {miss}"
T_FAIL, T_BIAS = "|err|>0.25", "|cell bias|>0.15"
ROWS = [("trivial (mean degree, p)", "degree, $p$"), ("bootstrap/HC SE only", "own SE only"),
        ("trivial + SE", "degree, $p$, SE"), ("leverage + endpoint coverage", "leverage, coverage"),
        ("model disagreement", "disagreement"), ("disagreement + SE", "disagreement + SE"), ("all", "all of the above")]
SCHEMES = [("leave-one-mechanism-out", "mech. held out", "o", "0.1", "k"), ("leave-one-graph-out", "graph held out", "s", "0.55", "0.55")]
MAPS = [("frac", "fraction"), ("frac_deg", "fraction + log $d$"), ("frac_quad", "fraction + quadratic"), ("both", "both"),
        ("count_dm", "count, de-meaned"), ("count", "count")]
# bottom row: marker shape and grey level only (colour is the feature map elsewhere in the paper)
PRED = [("trivial (mean degree, p)", "degree, $p$", "o", "w", "k"), ("bootstrap/HC SE only", "own SE", "s", "0.6", "0.6"),
        ("model disagreement", "disagreement", "D", "k", "k")]
assert set(a.predictors) >= {r[0] for r in ROWS}, "fig6: predictor set missing"
W, H = style.WIDTH_IN, 5.0
fig = plt.figure(figsize=(W, H))
X0, PW, GAP = 1.30, 1.95, 0.12          # left edge of first panel, panel width, gap (inches)
XL, XH = 0.1, 0.95
def ax_at(col, y0, h):
    x = X0 + col * (PW + GAP)
    ax = fig.add_axes([x / W, y0 / H, PW / W, h / H])
    ax.axvline(0.5, color="0.5", lw=0.8, ls=(0, (3, 2)), zorder=1)
    ax.set_xlim(XL, XH); ax.set_xticks([0.2, 0.4, 0.6, 0.8]); ax.set_xticklabels(["0.2", "0.4", "0.6", "0.8"])
    ax.tick_params(axis="y", length=0)
    return ax
top = [ax_at(c, 2.95, 1.42) for c in (0, 1)]
bot = [ax_at(c, 0.50, 1.55) for c in (0, 1)]
lo_seen = []
def seg(ax, r, y, mk, fc, ec, ms):
    ax.plot([r.auc_lo, r.auc_hi], [y, y], color=ec, lw=1.0, solid_capstyle="butt", zorder=2)
    ax.plot(r.auc, y, marker=mk, ms=ms, mfc=fc, mec=ec, mew=1.0, zorder=3, ls="")
    lo_seen.extend([r.auc_lo, r.auc_hi])
for ci, tg in enumerate((T_FAIL, T_BIAS)):
    at = a[a.target == tg]; ax = top[ci]
    assert len(at.thr.unique()) == 1
    for si, (sk, sl, mk, fc, ec) in enumerate(SCHEMES):
        for ri, (pk, _) in enumerate(ROWS):
            r = at[(at.scheme == sk) & (at.predictors == pk)]
            assert len(r) == 1, f"fig6A: {tg}/{sk}/{pk}: {len(r)} rows"
            seg(ax, r.iloc[0], ri + (si - 0.5) * 0.28, mk, "w" if si else fc, ec, 4.2)
    ax.set_ylim(len(ROWS) - 0.4, -0.7)
    ax.set_yticks(range(len(ROWS)))
    ax.set_yticklabels([r[1] for r in ROWS] if ci == 0 else [])
    bt = bm[(bm.target == tg) & (bm.scheme == "leave-one-mechanism-out")]; ax = bot[ci]
    for pi, (pk, pl, mk, fc, ec) in enumerate(PRED):
        for mi, (mk_, _) in enumerate(MAPS):
            r = bt[(bt.feature_map == mk_) & (bt.predictors == pk)]
            assert len(r) == 1, f"fig6B: {tg}/{mk_}/{pk}: {len(r)} rows"
            seg(ax, r.iloc[0], mi + (pi - 1) * 0.24, mk, fc, ec, 4.0)
    ax.set_ylim(len(MAPS) - 0.4, -0.7)
    ax.set_yticks(range(len(MAPS)))
    ax.set_yticklabels([m[1] for m in MAPS] if ci == 0 else [])
for ax in top + bot:
    ax.set_xlabel("AUC (dashed line: chance)")
assert min(lo_seen) > XL and max(lo_seen) < XH, "fig6: an interval leaves the axis"
for ci, ttl in enumerate(("failed replicate ($|$error$|>0.25$)", "bias-driven cell ($|$bias$|>0.15$)")):
    fig.text((X0 + ci * (PW + GAP)) / W, 4.97 / H, ttl, fontsize=style.MIN_PT, va="top")
fig.text(0.01 / W * 1, 4.60 / H, "A  fraction map", fontsize=style.MIN_PT, va="center", fontweight="bold")
fig.text(0.01 / W * 1, 2.30 / H, "B  every feature map,\n    mech. held out", fontsize=style.MIN_PT, va="center", fontweight="bold")
hs = [plt.Line2D([], [], marker=m, ls="-", color=ec, mfc=("w" if i else fc), mec=ec, ms=4.2, label=sl) for i, (_, sl, m, fc, ec) in enumerate(SCHEMES)]
fig.legend(handles=hs, loc="center left", ncol=2, frameon=False, fontsize=style.MIN_PT, bbox_to_anchor=(X0 / W, 4.60 / H), columnspacing=0.8, handletextpad=0.2, borderaxespad=0.0)
hs = [plt.Line2D([], [], marker=m, ls="-", color=ec, mfc=fc, mec=ec, ms=4.0, label=pl) for (_, pl, m, fc, ec) in PRED]
fig.legend(handles=hs, loc="center left", ncol=3, frameon=False, fontsize=style.MIN_PT, bbox_to_anchor=(X0 / W, 2.30 / H), columnspacing=0.8, handletextpad=0.2, borderaxespad=0.0)
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
fig.savefig(out)
print("fig6:", data.provenance(), "| replicates per AUC", sorted(a.n.unique()), "| targets", T_FAIL, T_BIAS)
