"""Fig: RMSE (colour) and bias (text) for every estimator x mechanism, gamma=1, Bernoulli(0.5), E2. Also writes the full E2 table."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import style; style.setup(); plt = style.plt
import matplotlib.colors as mc

ESTS = ["dm", "hajek", "thr", "linf", "linc", "quad", "twohop", "rich", "truef", "truefd", "gbm"]
MECH_LABEL = {"linear": "linear", "count": "count", "convex": "convex", "saturating": "saturating", "threshold": "threshold",
              "twohop": "two-hop", "interact": "interaction", "hetero": "hetero."}
GRAPHS = {"kindegofb": "ego-Facebook", "kindstanford3": "Stanford3"}

def main(outdir):
    df = load("E2")
    s = aggregate(per_instance(df))
    s.to_csv(os.path.join(RES, "tables", "E2_summary.csv"), index=False)
    s1 = s[s.gamma == 1.0]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True)
    for ax, (g, gl) in zip(axes, GRAPHS.items()):
        t = s1[s1.graph == g]
        M = np.full((len(MECH_LABEL), len(ESTS)), np.nan); B = M.copy()
        for i, m in enumerate(MECH_LABEL):
            for j, e in enumerate(ESTS):
                r = t[(t.mech == m) & (t.est == e)]
                if len(r): M[i, j] = r.rmse.iloc[0]; B[i, j] = r.bias.iloc[0]
        im = ax.imshow(np.clip(M, 0, 1.5), cmap="Blues", vmin=0, vmax=1.5, aspect="auto")
        for i in range(M.shape[0]):
            for j in range(M.shape[1]):
                if np.isfinite(M[i, j]):
                    ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=6.3,
                            color="white" if M[i, j] > 0.8 else style.INK)
                else:
                    ax.text(j, i, "n/a", ha="center", va="center", fontsize=5.5, color=style.INK2)
        ax.set_xticks(range(len(ESTS))); ax.set_xticklabels([style.EST_STYLE[e][0] for e in ESTS], rotation=55, ha="right")
        ax.set_yticks(range(len(MECH_LABEL))); ax.set_yticklabels(list(MECH_LABEL.values()))
        ax.set_title(gl); ax.grid(False)
    fig.colorbar(im, ax=axes, shrink=0.8, label="RMSE (clipped at 1.5)")
    fig.savefig(os.path.join(outdir, "fig_heatmap.pdf")); print("saved heatmap")

if __name__ == "__main__":
    main(os.path.join(os.path.dirname(RES), "paper", "figs"))
