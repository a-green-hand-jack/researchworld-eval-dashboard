"""Fig 3 (claim C3): amplification k_noise/k_found against z*N/sqrt(n_eff).

usage: python3 fig3_amplification.py RESULTS_TABLES_DIR OUT.pdf
Reads conclusions.csv, attacks.csv, noise.csv. Pair-order, half-win ties, strategy 'best'.
k_noise is the matched-magnitude size (fitted random-shift law reaches Delta_hat), not a measured
half-probability size. Left: deletion, with the cluster-deletion value joined to the vote-level
one by a segment (the plain-vs-cluster band). Right: flip. Open markers: k_noise beyond N (extrapolated
past the data). Dashed lines: amplification 2 and 10 (decision rules). NBA drawn as binned median and 10-90%.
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
noi = pd.read_csv(f"{args.tables}/noise.csv")
print(style.provenance(args.tables, ["conclusions.csv", "attacks.csv", "noise.csv"]))
con = con[(con.type == "pair_order") & (con.tie_handling == "half")]
for t in (con, att, noi):
    t["key"] = t.conclusion_id.map(style.pair_key)
a = att[att.key.notna() & (att.strategy == "best") & ~att.censored][["key", "budget_type", "k_found"]]
pert = {"delete": "random_delete", "flip": "random_flip"}

fig, axs = plt.subplots(1, 2, figsize=(V["text_width_in"], 2.6), sharey=True)
for ax, bud, title in zip(axs, ["delete", "flip"], ["delete vs random deletion", "flip vs random flip"]):
    n = noi[noi.perturbation == pert[bud]].rename(columns={"k_noise_matched_magnitude": "kn"})
    d = n[["key", "dataset", "kn", "extrapolated_beyond_N", "z", "n_eff", "N"]].merge(
        a[a.budget_type == bud][["key", "k_found"]], on="key")
    d = d.merge(con[["key", "passes_ci"]], on="key")
    d = d[d.passes_ci]
    d["x"] = d.z * d.N / np.sqrt(d.n_eff); d["amp"] = d.kn / d.k_found
    if bud == "delete":
        c = noi[noi.perturbation == "random_cluster_delete"][["key", "k_noise_matched_magnitude"]]
        d = d.merge(c.rename(columns={"k_noise_matched_magnitude": "kn_cl"}), on="key", how="left")
        d["amp_cl"] = d.kn_cl / d.k_found
    beyond = []
    for key, (name, colr, mk) in style.DATASETS.items():
        s = d[d.dataset == key]
        if s.empty:
            continue
        if len(s) > 500:
            ax.plot(s.x, s.amp, mk, color=colr, ms=1.5, mec="none", alpha=0.08, ls="none", rasterized=True)
            xc, m, lo, hi = style.binned(s.x, s.amp)
            ax.fill_between(xc, lo, hi, color=colr, alpha=0.25, lw=0)
            ax.plot(xc, m, "-", color=colr, marker=mk, ms=3, label=name)
            beyond.append(f"{name.split(' (')[0]} {s.extrapolated_beyond_N.mean():.0%}")
            continue
        if bud == "delete":
            for r in s.dropna(subset=["amp_cl"]).itertuples():
                ax.plot([r.x, r.x], [r.amp, r.amp_cl], "-", color=colr, lw=0.7, alpha=0.7)
        dr, ex = s[~s.extrapolated_beyond_N], s[s.extrapolated_beyond_N]
        ax.plot(dr.x, dr.amp, mk, color=colr, ms=5, mec="none", ls="none", label=name)
        ax.plot(ex.x, ex.amp, mk, mfc="none", mec=colr, ms=5, mew=0.6, ls="none")
    ax.text(0.03, 0.97, "$k_{noise}>N$ for " + ", ".join(beyond) + "\nof conclusions", transform=ax.transAxes,
            ha="left", va="top", fontsize=V["min_font_pt"])
    for y in (2, 10):
        ax.axhline(y, color="k", lw=0.7, ls="--")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.grid(True, which="major")
    style.plain_log(ax)
    ax.set_xlabel(r"$z\,N/\sqrt{n_{\mathrm{eff}}}$"); ax.set_title(title)
axs[0].set_ylabel(r"amplification $k_{\mathrm{noise}}/k_{\mathrm{found}}$")
h, l = axs[0].get_legend_handles_labels()
h += [Line2D([], [], marker="o", color="k", mec="k", ls="none", ms=4),
      Line2D([], [], marker="o", mfc="none", mec="k", ls="none", ms=4),
      Line2D([], [], color="k", lw=0.7)]
l += ["$k_{noise}\\leq N$", "$k_{noise}>N$ (extrapolated)", "to cluster-bootstrap value"]
fig.legend(h, l, loc="upper center", ncol=3, fontsize=V["min_font_pt"], handletextpad=0.3,
           columnspacing=1.0, bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0, 1, 0.82))
style.check_fonts(fig, V["min_font_pt"])
fig.savefig(args.out)
print("wrote", args.out, f"{style.check_width(args.out, V['text_width_in']):.2f} in wide")
