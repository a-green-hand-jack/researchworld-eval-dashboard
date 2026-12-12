"""Fig: multi-level (dose-varying) designs (E9). Same number of periods T for the repeated-Bernoulli(0.5) comparison."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import style; style.setup(); plt = style.plt

DESIGNS = ["levels_0.5", "levels_0.5-0.5-0.5-0.5-0.5", "levels_0.5-0.5-0.5-0.5-0.5-0.5-0.5-0.5-0.5",
           "levels_0.3-0.5-0.7", "levels_0.1-0.3-0.5-0.7-0.9", "levels_0.1-0.2-0.3-0.4-0.5-0.6-0.7-0.8-0.9"]
DLAB = ["T=1\n.5", "T=5\n.5", "T=9\n.5", "T=3\n.3-.7", "T=5\n.1-.9", "T=9\n.1-.9"]
GR = [("kinder_n4000_d20", "ER d=20"), ("kinder_n4000_d100", "ER d=100"), ("kindws_n4000_d20_beta0.05", "WS d=20"),
      ("kindegofb", "ego-FB"), ("kindstanford3", "Stanford3")]
ESTS = ["linf", "quad", "rich", "truefd"]

def main(outdir):
    df = load("E9")
    s = aggregate(per_instance(df)); s.to_csv(os.path.join(RES, "tables", "E9_summary.csv"), index=False)
    fig, axes = plt.subplots(2, len(GR), figsize=(7.4, 3.5), sharey="row")
    for r, mech in enumerate(["linear", "threshold"]):
        for c, (g, gl) in enumerate(GR):
            ax = axes[r, c]
            for e in ESTS:
                lab, col, mk, ls = style.EST_STYLE[e]
                t = s[(s.graph == g) & (s.mech == mech) & (s.est == e)].set_index("design")
                x = np.arange(len(DESIGNS))
                y = np.array([t.rmse.get(d, np.nan) for d in DESIGNS])
                ax.plot(x, y, marker=mk, color=col, ls=ls, label=lab, ms=3.5, lw=1.1)
                ax.fill_between(x, [t.rmse_lo.get(d, np.nan) for d in DESIGNS], [t.rmse_hi.get(d, np.nan) for d in DESIGNS], color=col, alpha=0.12, lw=0)
            ax.set_yscale("log"); ax.set_xticks(range(len(DESIGNS))); ax.set_xticklabels(DLAB, fontsize=5.8)
            if r == 0: ax.set_title(gl, fontsize=7.5)
            if c == 0: ax.set_ylabel(f"RMSE ({mech})")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout(); fig.savefig(os.path.join(outdir, "fig_levels.pdf")); print("saved levels")

if __name__ == "__main__":
    main(os.path.join(os.path.dirname(RES), "paper", "figs"))
