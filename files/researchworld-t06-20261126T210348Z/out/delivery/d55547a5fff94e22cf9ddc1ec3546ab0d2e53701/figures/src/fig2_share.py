"""Fig 2 (claims C1, C4): k_found/N against z, deletion (left) and flip (right).

usage: python3 fig2_share.py RESULTS_TABLES_DIR OUT.pdf
Reads conclusions.csv, attacks.csv. Pair-order conclusions, half-win ties, strategy 'best'.
Datasets with more than 500 conclusions (NBA) are drawn as a faint cloud of passing conclusions.
Filled = passes the cluster-bootstrap CI test, open = fails it; dotted vertical line at z=2.
"""
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

ap = argparse.ArgumentParser()
ap.add_argument("tables"); ap.add_argument("out")
args = ap.parse_args()
V = style.VENUE
style.apply(V["text_width_in"], V["min_font_pt"])
con = pd.read_csv(f"{args.tables}/conclusions.csv")
att = pd.read_csv(f"{args.tables}/attacks.csv")
print(style.provenance(args.tables, ["conclusions.csv", "attacks.csv"]))
con = con[(con.type == "pair_order") & (con.tie_handling == "half")]
a = att[att.strategy == "best"].merge(con[["conclusion_id", "z", "N", "passes_ci", "n_pair_direct"]], on="conclusion_id")
a["share"] = a.k_found / a.N

fig, axs = plt.subplots(1, 2, figsize=(V["text_width_in"], 2.6), sharex=True, sharey=True)
for ax, bud, title in zip(axs, ["delete", "flip"], ["delete $k$ votes", "flip $k$ votes"]):
    for key, (name, colr, mk) in style.DATASETS.items():
        s = a[(a.dataset == key) & (a.budget_type == bud)]
        if s.empty:
            continue
        nod = s[s.n_pair_direct.fillna(1) == 0]     # pair never played directly: Fisher z not comparable, drawn apart
        s = s[s.n_pair_direct.fillna(1) > 0]
        if len(nod):
            ax.plot(nod.z, nod.share, "x", color=colr, ms=2.5, mew=0.5, alpha=0.3, ls="none",
                    rasterized=True)
        if len(s) > 500:     # NBA: thousands of conclusions, drawn as a faint cloud (passing ones only)
            ok = s[s.passes_ci]
            ax.plot(ok.z, ok.share, mk, color=colr, ms=1.8, mec="none", alpha=0.12, ls="none",
                    rasterized=True, label=name)
            continue
        ok, bad = s[s.passes_ci], s[~s.passes_ci]
        ax.plot(bad.z, bad.share, mk, mfc="none", mec=colr, ms=5, mew=0.6, ls="none")
        ax.plot(ok.z, ok.share, mk, color=colr, ms=5, mec="none", ls="none", label=name)
        for r in s[s.censored].itertuples():     # no attack within the cap: arrow, not a value
            ax.annotate("", xy=(r.z, r.share * 2.2), xytext=(r.z, r.share),
                        arrowprops=dict(arrowstyle="->", color=colr, lw=0.8))
    for y, lab in [(1e-3, "0.1%"), (1e-2, "1%")]:
        ax.axhline(y, color="k", lw=0.7, ls="--")
        ax.text(1.0, y * 1.15, lab, transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=V["min_font_pt"])
    ax.axvline(2, color="0.5", lw=0.6, ls=":")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.grid(True, which="major")
    style.plain_log(ax)
    ax.set_xlabel(r"strength of the conclusion $z$"); ax.set_title(title)
axs[0].set_ylabel(r"share of the votes, $k_{\mathrm{found}}/N$")
h, l = style.dataset_handles(set(a.dataset))
h += [Line2D([], [], marker="o", color="k", mec="k", ls="none", ms=4),
      Line2D([], [], marker="o", mfc="none", mec="k", ls="none", ms=4)]
h += [Line2D([], [], marker="x", color="0.4", ls="none", ms=3)]
l += ["filled: passes CI test", "open: fails it", "x: pair never played directly"]
fig.legend(h, l, loc="upper center", ncol=3, fontsize=V["min_font_pt"], handletextpad=0.3,
           columnspacing=1.0, bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0, 1, 0.84))
style.check_fonts(fig, V["min_font_pt"])
fig.savefig(args.out)
print("wrote", args.out, f"{style.check_width(args.out, V['text_width_in']):.2f} in wide")
