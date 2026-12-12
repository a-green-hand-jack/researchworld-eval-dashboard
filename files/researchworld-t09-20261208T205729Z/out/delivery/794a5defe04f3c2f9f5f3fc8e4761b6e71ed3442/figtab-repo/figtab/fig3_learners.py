"""Fig 3 (claim H4: a flexible learner is no cure for the extrapolation bias: with the same covariates, boosting under
Bernoulli randomisation stays biased where the response is not flat at the edges, as predicted from the edge values of
the response; graph-cluster designs, whose exposure support reaches both ends, shrink it).

Grid: rows = design (Bernoulli, graph-cluster, diversified graph-cluster), columns = response shape; x = treated share p;
y = bias / direct effect of each learner (h4), 95% t-interval over graph draws. Black crosses = edge-extrapolation
prediction for a constant-extrapolating learner (mean over cells of `edge_pred_bias`), to be read against boosting.
Usage: python3 -I figtab/fig3_learners.py RESULTS_ROOT OUT.pdf   (RESULTS_ROOT holds h4/*.csv.gz)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib.pyplot as plt
import style, load

MECHS = [("concave", "concave"), ("linear", "linear"), ("convex", "convex"), ("thr", "threshold")]
DESIGNS = [("bern", "Bernoulli"), ("gcr", "Graph-cluster"), ("gcr_div", "Diversified GCR")]

def main(root, out):
    style.apply()
    df = load.load_exp(root, "h4")
    S = {e: load.cell_summary(df, e, by=("cell",)) for e in style.LEARNER}
    edge = df.groupby("cell")["edge_pred_bias"].mean()
    fig, axs = plt.subplots(3, 4, figsize=style.fig_size(1.0, 0.72), sharex=True, sharey=True,
                            gridspec_kw=dict(wspace=0.12, hspace=0.18))
    for i, (kind, dname) in enumerate(DESIGNS):
        for j, (mech, mname) in enumerate(MECHS):
            ax = axs[i, j]
            ax.axhline(0, color=style.COL["grey"], lw=0.6)
            for e, (lab, col, mk) in style.LEARNER.items():
                s = S[e]; m = s[(s.kind == kind) & (s.mech == mech)].sort_values("p")
                if m.empty: continue
                off = {"ols_frac": -0.012, "ols_quad": -0.006, "lasso": 0.0, "gbm": 0.006, "oracle": 0.012}[e]
                ax.errorbar(m.p + off, m.bias, yerr=m.ci, fmt=mk, ms=3, lw=0.6, elinewidth=0.5, color=col,
                            mfc=col if e not in ("oracle",) else col, label=lab, capsize=0)
            m = S["gbm"]; m = m[(m.kind == kind) & (m.mech == mech)].sort_values("p")
            ax.plot(m.p, edge.reindex(m.cell).values, "+", color="k", ms=6, mew=0.8, label="edge prediction")
            if i == 0: ax.set_title(mname, loc="left")
            if j == 0: ax.set_ylabel(dname)
            if i == 2: ax.set_xlabel("treated share $p$")
            ax.set_xticks([0.2, 0.5, 0.8]); ax.set_xlim(0.1, 0.9)
    pts = np.concatenate([np.asarray(ln.get_ydata(), float) for ax in axs.flat for ln in ax.lines if len(ln.get_ydata()) > 1])
    lo, hi = np.nanmin(pts), np.nanmax(pts); pad = 0.1 * (hi - lo)
    axs[0, 0].set_ylim(lo - pad, hi + pad)
    fig.supylabel("bias / direct effect", fontsize=style.MIN_PT + 1, x=0.02)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=6, handlelength=1.2, columnspacing=1.0)
    print(load.dropped_note(root, "h4"))
    style.check_min_type(fig)
    fig.savefig(out)
    n_nan = sum(int(s.n_nan.sum()) for s in S.values())
    print(f"cells={len(S['gbm'])} NaN replications={n_nan} G={sorted(S['gbm'].G.unique())} R={sorted(S['gbm'].R.unique())}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
