"""Fig 1 (claim C2): log k_found against log z, raw (left) and divided by sqrt(n_eff) (right).

usage: python3 fig1_collapse.py RESULTS_TABLES_DIR OUT.pdf [--budget delete|flip]
Reads conclusions.csv, attacks.csv, fits.csv. Pair-order conclusions, half-win tie handling,
strategy 'best' (smallest refit-verified attack found). Passing conclusions filled, non-passing open,
censored (no attack within the cap) drawn as an arrow at the cap, not dropped.
"""
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import style

ap = argparse.ArgumentParser()
ap.add_argument("tables"); ap.add_argument("out"); ap.add_argument("--budget", default="delete")
args = ap.parse_args()
style.apply(style.VENUE["text_width_in"], style.VENUE["min_font_pt"])

con = pd.read_csv(f"{args.tables}/conclusions.csv")
att = pd.read_csv(f"{args.tables}/attacks.csv")
fits = pd.read_csv(f"{args.tables}/fits.csv")
print(style.provenance(args.tables, ["conclusions.csv", "attacks.csv", "fits.csv"]))

con = con[(con.type == "pair_order") & (con.tie_handling == "half")]
a = att[(att.strategy == "best") & (att.budget_type == args.budget)]
d = a.merge(con[["conclusion_id", "z", "n_eff", "N", "passes_ci", "n_pair_direct"]], on="conclusion_id")
d["y_raw"] = d.k_found
d["y_scaled"] = d.k_found / np.sqrt(d.n_eff)

w = style.VENUE["half_width_in"]
fig, axs = plt.subplots(1, 2, figsize=(style.VENUE["text_width_in"], 2.9), sharex=True)
for ax, col, lab in zip(axs, ["y_raw", "y_scaled"],
                        [r"$k_{\mathrm{found}}$ (votes)", r"$k_{\mathrm{found}}/\sqrt{n_{\mathrm{eff}}}$"]):
    for key, (name, colr, mk) in style.DATASETS.items():
        s = d[d.dataset == key]
        if s.empty:
            continue
        nod = s[s.n_pair_direct.fillna(1) == 0]     # pair never played directly: Fisher z not comparable, drawn apart
        s = s[s.n_pair_direct.fillna(1) > 0]
        if len(nod):
            ax.plot(nod.z, nod[col], "x", color=colr, ms=2.5, mew=0.5, alpha=0.3, ls="none", rasterized=True)
        big = len(s) > 500
        ms = 3 if big else 6
        ok, bad = s[s.passes_ci], s[~s.passes_ci]
        ax.plot(bad.z, bad[col], mk, mfc="none", mec=colr, ms=ms, mew=0.5, alpha=0.5, ls="none")
        ax.plot(ok.z, ok[col], mk, color=colr, ms=ms, alpha=0.5 if big else 0.9, mec="none", ls="none",
                label=name)
        cen = s[s.censored]
        if len(cen):
            ax.plot(cen.z, cen[col], mk, color=colr, ms=ms, mec="none", ls="none")
            for r in cen.itertuples():   # no attack within the cap: k_found is the cap, a lower limit
                ax.annotate("", xy=(r.z, getattr(r, col) * 2.2), xytext=(r.z, getattr(r, col)),
                            arrowprops=dict(arrowstyle="->", color=colr, lw=0.8))
    ax.set_xscale("log"); ax.set_yscale("log")
    style.plain_log(ax)
    ax.set_xlabel(r"strength of the conclusion $z$")
    ax.set_ylabel(lab)
    ax.grid(True, which="major")
    ok = d[d.passes_ci]
    if len(ok):
        zz = np.array([ok.z.min(), ok.z.max()])
        if col == "y_scaled":      # slope-1 reference through the pooled median of k/(sqrt(n_eff) z)
            c0 = np.median(ok.y_scaled / ok.z); ax.plot(zz, c0 * zz, "k--", lw=0.8, label=f"slope 1 (a={c0:.2f})")
        else:
            c0 = np.median(ok.y_raw / (ok.z * np.sqrt(ok.n_eff)))
from matplotlib.lines import Line2D
h, l = style.dataset_handles(set(d.dataset))
h += axs[1].get_legend_handles_labels()[0][-1:]; l += axs[1].get_legend_handles_labels()[1][-1:]   # slope line
h += [Line2D([], [], marker="o", color="k", mec="k", ls="none", ms=4),
      Line2D([], [], marker="o", mfc="none", mec="k", ls="none", ms=4)]
h += [Line2D([], [], marker="x", color="0.4", ls="none", ms=3)]
l += ["filled: passes CI test", "open: fails it", "x: pair never played directly"]
for ax in axs:
    ax.axvline(2, color="0.5", lw=0.6, ls=":")
leg = fig.legend(h, l, loc="upper center", ncol=2, fontsize=style.VENUE["min_font_pt"],
                 handletextpad=0.3, columnspacing=1.0, bbox_to_anchor=(0.5, 1.0))
f = fits[(fits.budget == args.budget) & fits.spec.str.startswith(f"log k_{args.budget} ~ dataset FE")
         & fits.term.isin(["b_log_z", "d_log_neff"])]
txt = ", ".join(f"{r.term.split('_')[0]}={r.estimate:.2f}" for r in f.itertuples())
v = fits[(fits.budget == args.budget) & fits.spec.str.startswith("variant: passing conclusions whose pair has")
         & fits.term.isin(["b_log_z", "d_log_neff"])]
txt2 = ", ".join(f"{r.term.split('_')[0]}={r.estimate:.2f}" for r in v.itertuples())
axs[1].set_title(f"pooled fit, all passing: {txt}\ndirect votes only (no x): {txt2}", fontsize=style.VENUE["min_font_pt"])
fig.tight_layout(rect=(0, 0, 1, 0.78))
style.check_fonts(fig, style.VENUE["min_font_pt"])
fig.savefig(args.out)
print("wrote", args.out, f"{style.check_width(args.out, style.VENUE['text_width_in']):.2f} in wide")
