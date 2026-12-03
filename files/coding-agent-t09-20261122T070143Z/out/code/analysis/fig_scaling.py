"""Fig: scaling of regression error with n and degree (E1) and leverage prediction."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import style; style.setup(); plt = style.plt

NS = [1000, 2000, 4000, 8000, 16000]; DS = [5, 10, 20, 50, 100]
DCOL = {5: style.C["blue"], 10: style.C["orange"], 20: style.C["aqua"], 50: style.C["violet"], 100: style.C["magenta"]}

def main(outdir):
    df = load("E1")
    s = aggregate(per_instance(df)); s.to_csv(os.path.join(RES, "tables", "E1_summary.csv"), index=False)
    s["d_nom"] = s.graph.str.extract(r"_d(\d+)")[0].astype(int)
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.5))
    ax = axes[0]
    for d in DS:
        t = s[(s.mech == "linear") & (s.est == "truefd") & (s.d_nom == d)].sort_values("n_nom")
        ax.errorbar(t.n_nom, t.rmse, yerr=[t.rmse - t.rmse_lo, t.rmse_hi - t.rmse], color=DCOL[d], marker="o", ms=3.5, lw=1.1,
                    capsize=1.5, label=f"d={d}")
        ax.plot(t.n_nom, t.pred_sd, color=DCOL[d], ls=(0, (2, 2)), lw=0.9)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("n"); ax.set_ylabel("RMSE of $\\hat\\tau$")
    ax.set_title("(a) linear exposure; dashed: leverage pred.", fontsize=7.5); ax.legend(ncol=1, frameon=False, fontsize=6.5)
    ax = axes[1]
    for n in NS:
        t = s[(s.mech == "linear") & (s.est == "truefd") & (s.n_nom == n)].sort_values("d_nom")
        ax.plot(t.d_nom, t.rmse * np.sqrt(t.n), marker="o", ms=3.5, lw=1.1, label=f"n={n}")
    dd = np.array([5, 100]); ax.plot(dd, 0.5 * 1.4 * np.sqrt(dd + 1) * 1.0 + 0, color="k", ls=":", lw=0.9, label="$\\propto\\sqrt{1+d}$")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("mean degree d"); ax.set_ylabel("RMSE $\\times\\sqrt{n}$")
    ax.set_title("(b) collapse in $n$", fontsize=7.5); ax.legend(frameon=False, fontsize=6.0, ncol=2)
    ax = axes[2]
    for e, mech in [("linc", "count"), ("truefd", "count"), ("linf", "count")]:
        lab, col, mk, ls = style.EST_STYLE[e]
        t = s[(s.mech == mech) & (s.est == e) & (s.d_nom == 20)].sort_values("n_nom")
        ax.errorbar(t.n_nom, t.rmse, yerr=[t.rmse - t.rmse_lo, t.rmse_hi - t.rmse], color=col, marker=mk, ls=ls, ms=3.5, lw=1.1, capsize=1.5, label=lab)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("n"); ax.set_ylabel("RMSE")
    ax.set_title("(c) count exposure, d=20", fontsize=7.5); ax.legend(frameon=False, fontsize=6.5)
    fig.tight_layout(); fig.savefig(os.path.join(outdir, "fig_scaling.pdf")); print("saved scaling")

if __name__ == "__main__":
    main(os.path.join(os.path.dirname(RES), "paper", "figs"))
