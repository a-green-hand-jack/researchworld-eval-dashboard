"""Fig: assignment design vs regression error (E3). Rows: mechanism (linear, threshold); columns: graph."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import style; style.setup(); plt = style.plt

DESIGNS = ["bern_0.5", "partial_0.5_0.25", "partial_0.5_0.5", "partial_0.5_0.75", "partial_0.5_0.9", "cluster_0.5", "graded"]
DLAB = ["Bern", "ρ=.25", "ρ=.5", "ρ=.75", "ρ=.9", "cluster", "graded"]
GR = [("kindws_n4000_d20_beta0.05", "WS (cut 8%)"), ("kindsbm_n4000_d20_K20_mu0.1", "SBM (cut 10%)"), ("kindegofb", "ego-FB (cut 4%)"),
      ("kinder_n4000_d20", "ER (cut 73%)"), ("kindstanford3", "Stanford3 (cut 46%)")]
ESTS = ["dm", "linf", "rich", "truefd"]

def main(outdir):
    s = pd.read_csv(os.path.join(RES, "tables", "E3_summary.csv"), keep_default_na=False, na_values=[""])
    fig, axes = plt.subplots(2, len(GR), figsize=(7.4, 3.6), sharey="row")
    for r, mech in enumerate(["linear", "threshold"]):
        for c, (g, gl) in enumerate(GR):
            ax = axes[r, c]
            for e in ESTS:
                lab, col, mk, ls = style.EST_STYLE[e]
                t = s[(s.graph == g) & (s.mech == mech) & (s.est == e)].set_index("design")
                y = [t.rmse.get(d, np.nan) for d in DESIGNS]
                lo = [t.rmse_lo.get(d, np.nan) for d in DESIGNS]; hi = [t.rmse_hi.get(d, np.nan) for d in DESIGNS]
                x = np.arange(len(DESIGNS))
                ax.plot(x, y, marker=mk, color=col, ls=ls, label=lab, ms=3.5, lw=1.1)
                ax.fill_between(x, lo, hi, color=col, alpha=0.12, lw=0)
            ax.set_xticks(range(len(DESIGNS))); ax.set_xticklabels(DLAB, rotation=60, ha="right", fontsize=6.5)
            if r == 0: ax.set_title(gl, fontsize=7.5)
            if c == 0: ax.set_ylabel(f"RMSE ({mech})")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "fig_design.pdf")); print("saved design")

if __name__ == "__main__":
    main(os.path.join(os.path.dirname(RES), "paper", "figs"))
