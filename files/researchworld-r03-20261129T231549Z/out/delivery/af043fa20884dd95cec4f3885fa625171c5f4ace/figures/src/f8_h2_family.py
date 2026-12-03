"""F8: the H2 family on fresh seeds 10-14 (selector minus random or facility, RMSE on the 40 common targets, z-scale; negative favours
the selector), with 95% bootstrap intervals over 95 models. Top: S1 (Bayesian greedy) at k = 1, 2, 3; bottom: S2 (history-CV greedy) at
k = 8, 12, 20. Filled marker: a claim of the declared family (Holm over 27, CI excludes 0); open: tested but not claimed, or exploratory.
Context from the earlier (primary) family (its own seeds, Holm over 56): facility and the unregularised leverage greedy minus random at k = 1, 2, 3.
Data: results/h2_family_tests.csv, results/common_rnd20.csv."""
import sys
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from style import setup, panel_label, FULL

RES, OUT = sys.argv[1], sys.argv[2]
h = pd.read_csv(f"{RES}/h2_family_tests.csv")
e = pd.read_csv(f"{RES}/common_rnd20.csv")
e = e[e.family == "primary"]
e["claim"] = (e.p_holm < 0.05) & ((e.ci_lo > 0) | (e.ci_hi < 0))
PRED = [("fa", "factor-analysis"), ("ridge", "ridge"), ("knn", "kNN")]
OR, BL, PK, SK = "#E69F00", "#0072B2", "#CC79A7", "#56B4E9"


def get_h(fam, sel, ref, pred, k):
    r = h[(h.family == fam) & (h.selector == sel) & (h.reference == ref) & (h.predictor == pred) & (h.k == k)]
    assert len(r) == 1, (fam, sel, ref, pred, k)
    r = r.iloc[0]
    return r.mean_diff, r.ci_lo, r.ci_hi, bool(r.claim)


def get_e(sel, pred, k):
    r = e[(e.selector == sel) & (e.predictor == pred) & (e.k == k)]
    assert len(r) == 1
    r = r.iloc[0]
    return r.diff_common_vs_random, r.ci_lo, r.ci_hi, bool(r.claim)


# series: (label, colour, marker, getter(pred, k) -> (d, lo, hi, filled) or None)
TOP = [("Bayesian greedy $-$ random (declared)", OR, "o", lambda p, k: get_h("H2a", "S1", "random", p, k)),
       ("Bayesian greedy $-$ facility (exploratory)", OR, "D", lambda p, k: get_h("exploratory", "S1", "facility", p, k)),
       ("facility $-$ random (earlier family)", BL, "s", lambda p, k: get_e("facility", p, k) if p != "fa" else None),
       ("leverage greedy $-$ random (earlier family)", PK, "d", lambda p, k: get_e("aopt", p, k) if p != "fa" else None)]
BOT = [("history-CV greedy $-$ random (declared)", OR, "o", lambda p, k: get_h("H2b", "S2", "random", p, k)),
       ("history-CV greedy $-$ facility (declared)", OR, "D", lambda p, k: get_h("H2b'", "S2", "facility", p, k)),
       ("hybrid $-$ random (exploratory)", SK, "X", lambda p, k: get_h("exploratory", "S3", "random", p, k)),
       ("facility $-$ random (exploratory)", BL, "s", lambda p, k: get_h("exploratory", "facility", "random", p, k))]


def draw(ax, series, ks, pred, ys):
    n = len(series)
    w = 0.7
    ax.axhline(0, color="#333333", lw=0.7)
    for i, (lab, col, mk, g) in enumerate(series):
        for j, k in enumerate(ks):
            v = g(pred, k)
            if v is None:
                continue
            d, lo, hi, fill = v
            fill = fill and lab.endswith("(declared)") or (fill and "earlier family" in lab)
            ys.extend([lo, hi])
            x = j + (i - (n - 1) / 2) * w / n
            ax.plot([x, x], [lo, hi], color=col, lw=1.0, solid_capstyle="butt")
            ax.plot([x], [d], marker=mk, ms=3.6, mfc=col if fill else "white", mec=col, mew=0.9, ls="none")
    ax.set_xticks(range(len(ks))); ax.set_xticklabels(ks); ax.set_xlim(-0.55, len(ks) - 0.45)


setup()
H, FOOT, BLK, XB, PAN = 4.3, 0.2, 2.05, 0.38, 1.2   # inches: figure, footnote band, block, x-label band, panel
fig = plt.figure(figsize=(FULL, H))
for r, (series, ks, top, bot) in enumerate([(TOP, [1, 2, 3], 1.0, (FOOT + BLK + XB) / H), (BOT, [8, 12, 20], (FOOT + BLK) / H, (FOOT + XB) / H)]):
    gs = fig.add_gridspec(2, 3, height_ratios=[BLK - XB - PAN, PAN], hspace=0.0, wspace=0.12, top=top, bottom=bot, left=0.1, right=0.995)
    axs = [fig.add_subplot(gs[1, c]) for c in range(3)]
    ys = []
    for c, (pred, pname) in enumerate(PRED):
        ax = axs[c]
        draw(ax, series, ks, pred, ys)
        ax.set_xlabel("revealed tasks $k$")
        ax.set_title(f"({'abc'[c] if r == 0 else 'def'[c]}) {pname}", loc="center", fontsize=8, pad=2)
        if pred == "fa" and r == 0:
            ax.text(0.97, 0.95, "no factor-analysis\nrun in that family", transform=ax.transAxes, ha="right", va="top", fontsize=7.2, color="#555555")
    pad = 0.06 * (max(ys) - min(ys))
    for c, ax in enumerate(axs):
        ax.set_ylim(min(ys) - pad, max(ys) + pad)
        if c > 0:
            ax.tick_params(labelleft=False)
    axs[0].set_ylabel("RMSE minus reference")
    lax = fig.add_subplot(gs[0, :]); lax.axis("off")
    hs = [Line2D([], [], color=col, marker=mk, ms=3.6, lw=1.0, mfc=col, label=lab) for lab, col, mk, _ in series]
    lax.legend(handles=hs, loc="upper center", ncol=2, columnspacing=1.2, handletextpad=0.4, borderaxespad=0, labelspacing=0.3)
fig.text(0.5, 0.0, "Below 0 favours the first-named selector. Filled: claim by the declared rule; whiskers: 95% bootstrap CI.", ha="center", va="bottom", fontsize=7.2)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.03)
