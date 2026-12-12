"""Appendix figure (C2a): the floor estimate rho_hat = V_r/sigma^2 along capacity ladders fixed before the run.  Reads experiment-repo's
e2_capacity.csv (one row per pool, learner and rung: out-of-fold rho_hat with a 95% paired row-bootstrap interval) and
e2_capacity_summary.csv (best and top rung, largest interval upper end per ladder, and the reading), and e2_audit.csv (which pools have covariates; the audit upper end of the pools not swept).
Each ladder is a line over its rungs in order of capacity (the order of the rows of e2_capacity.csv within a ladder; the last rung must be the
`top_rung` of the summary); bars are the 95% intervals.  (a) the whole range; (b) the same points on the scale of the floor threshold
0.031 (the value at which the N->inf width ratio is 0.985).  The largest interval upper end of every ladder is recomputed here and must
equal the summary file."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from common import *

THRESH = round(1 / FLOOR_R ** 2 - 1, 3)   # 0.031: rho at which the N->inf ratio 1/sqrt(1+rho) is 0.985
DECLINE = "peaks below the top rungs, declines (outside the two pinned outcomes)"
LADDERS = [("alphafold", "hgb", "alphafold, boosted trees", OI["blue"], "o", "-"),
           ("alphafold", "rf", "alphafold, forest", OI["verm"], "s", "-"),
           ("alphafold", "mlp", "alphafold, network", OI["purple"], "^", "-"),
           ("census_education", "hgb", "census education, trees", OI["green"], "D", "--"),
           ("census_healthcare", "hgb", "census healthcare, trees", OI["orange"], "v", "--"),
           ("census_income", "hgb", "census income, trees", OI["black"], "P", "--"),
           ("gene_expression", "hgb", "gene expr., trees (f only)", OI["sky"], "<", "-."),
           ("gene_expression", "rf", "gene expr., forest (f only)", "#8C6D1F", ">", "-.")]


def main():
    a = args(__doc__)
    style()
    C = read(a.results, "e2_capacity.csv", ["dataset", "learner", "rung", "n_columns", "Vr_over_sigma2", "ci_lo", "ci_hi"])
    S = read(a.results, "e2_capacity_summary.csv", ["dataset", "learner", "n_rungs", "top_rung", "top_Vr", "max_ci_upper_all_rungs", "reading"])
    lad = {}
    for (ds, ln, *_rest) in LADDERS:
        g = C[(C.dataset == ds) & (C.learner == ln)].reset_index(drop=True)
        s = S[(S.dataset == ds) & (S.learner == ln)]
        if len(s) != 1 or len(g) != int(s.n_rungs.iloc[0]):
            sys.exit(f"e2_capacity_summary.csv does not describe the {len(g)} rungs of {ds}/{ln}")
        if str(g.rung.iloc[-1]) != str(s.top_rung.iloc[0]) or abs(g.ci_hi.max() - float(s.max_ci_upper_all_rungs.iloc[0])) > 1e-12 \
                or abs(g.Vr_over_sigma2.iloc[-1] - float(s.top_Vr.iloc[0])) > 1e-12:
            sys.exit(f"{ds}/{ln}: rows of e2_capacity.csv disagree with the summary (top rung, its value or the largest upper end)")
        want = {"hgb": ["50/7/0.1", "200/15/0.1", "600/31/0.1", "1500/63/0.05", "3000/127/0.05"], "rf": ["50", "10", "2"],
                "mlp": ["(32,32)", "(128,128)", "(256,256,256)"]}[ln]
        if list(g.rung.astype(str)) != want:
            sys.exit(f"{ds}/{ln}: rungs {list(g.rung)} are not the ladder the caption describes ({want})")
        lad[(ds, ln)] = g
    if len(S) != len(LADDERS) or len(C) != sum(len(g) for g in lad.values()):
        sys.exit("e2_capacity*.csv has ladders or rows this figure does not draw")
    FLAT = "flat (rule)"
    reading = {(r.dataset, r.learner): str(r.reading) for r in S.itertuples()}
    if not set(reading.values()) <= {DECLINE, FLAT} or reading[("alphafold", "mlp")] != FLAT:
        sys.exit(f"the readings of e2_capacity_summary.csv changed ({set(reading.values())}); the caption states them")
    trees = [k for k in lad if k[1] in ("hgb", "rf")]
    for k in trees:   # declining = peaks below the top rung, and the top rung is below zero
        dec = reading[k] == DECLINE
        if dec != (int(lad[k].Vr_over_sigma2.values.argmax()) + 1 < len(lad[k]) and lad[k].Vr_over_sigma2.iloc[-1] < 0):
            sys.exit(f"{k}: the file's reading ({reading[k]}) disagrees with the rungs; the caption states what the rungs show")
    A = read(a.results, "e2_audit.csv", ["dataset", "learner", "Vr_over_sigma2", "ci_hi"])
    swept = {d for d, *_ in LADDERS}
    un = A[~A.dataset.isin(swept)]
    if set(A[A.learner == "add3"].dataset) - swept or set(un.dataset) & set(A[A.learner == "add3"].dataset):
        sys.exit("a pool with covariates (an additive-in-(f, X) row in the audit) is not swept, or the sweep covers pools the audit does not list")
    if set(C.dataset) != swept or (C[C.dataset == "gene_expression"].n_columns != 1).any():
        sys.exit("the swept pools or the gene_expression column count differ from what the caption states")
    ug = un.sort_values("ci_hi").iloc[-1]
    unswept = (ug, un.dataset.nunique())

    fig, axs = plt.subplots(1, 2, figsize=(FULL_W, 2.75), gridspec_kw=dict(wspace=0.27, left=0.095, right=0.985, top=0.74, bottom=0.17))
    for ax, zoom in zip(axs, (False, True)):
        for i, (ds, ln, lab, col, mk, ls) in enumerate(LADDERS):
            g = lad[(ds, ln)]
            x = np.arange(1, len(g) + 1) + (i - 3.5) * 0.04
            ax.errorbar(x, g.Vr_over_sigma2, yerr=[g.Vr_over_sigma2 - g.ci_lo, g.ci_hi - g.Vr_over_sigma2], color=col, marker=mk, ms=3.2,
                        ls=ls, lw=0.8, elinewidth=0.6, capsize=0, zorder=3, clip_on=True)
        ax.axhline(THRESH, color="0.35", lw=0.7, ls=":", zorder=1)
        ax.axhline(0, color="0.6", lw=0.5, zorder=1)
        ax.set_xticks(range(1, 6))
        ax.set_xlim(0.6, 5.4)
        ax.set_xlabel("capacity rung (1 = smallest)")
    axs[0].set_ylim(-0.21, 0.06)
    axs[1].set_ylim(-0.055, 0.04)
    axs[0].set_ylabel(r"$\hat\rho=V_r/\sigma^2$, out of fold")
    axs[0].set_title("(a) whole range", loc="left")
    axs[1].set_title("(b) near the floor threshold", loc="left")
    axs[1].text(5.35, THRESH + 0.0015, f"{THRESH}", ha="right", va="bottom", fontsize=TICK_PT, color="0.3")
    h = [Line2D([], [], color=c, marker=m, ms=3.2, ls=l, lw=0.8, label=lab) for (_, _, lab, c, m, l) in LADDERS]
    fig.legend(handles=h, loc="upper center", ncol=4, bbox_to_anchor=(0.54, 1.0), columnspacing=0.8, handlelength=2.0, handletextpad=0.4)
    save(fig, a.out, "figa_capacity.pdf")
    write_caption(a.out, C, S, lad, unswept)


def write_caption(out, C, S, lad, unswept):
    (ug, nun) = unswept
    trees = [(k, g) for k, g in lad.items() if k[1] in ("hgb", "rf")]
    dec = [(k, g) for k, g in trees if g.Vr_over_sigma2.iloc[-1] < 0]
    flat = [(k, g) for k, g in trees if g.Vr_over_sigma2.iloc[-1] >= 0]
    assert len(flat) == 1 and flat[0][0] == ("gene_expression", "hgb")
    gh = flat[0][1]
    tops = [g.Vr_over_sigma2.iloc[-1] for _, g in dec]
    mlp = lad[("alphafold", "mlp")]
    mx = C.loc[C.ci_hi.idxmax()]
    sg = lambda v: f"{v:.3f}".replace("-", "$-$")
    same = abs(gh.Vr_over_sigma2.iloc[-1] - gh.Vr_over_sigma2.iloc[-2]) < 1e-9
    cap = ("Floor estimate along capacity ladders (claim C2a). Each line is a ladder of learners of $g$ fitted to the pool's own columns (gene expression: its one column, $f$), from the smallest to the largest capacity "
           "(boosted trees: 50 rounds of 7 leaves to 3000 of 127 leaves; forests: minimum leaf size 50, 10, 2; networks: $(32,32)$, $(128,128)$, $(256,256,256)$ units), fixed before the run; "
           f"the points are the out-of-fold estimate $\\hat\\rho=V_r/\\sigma^2$ ({len(C)} rows, {C.dataset.nunique()} pools) with 95\\% paired row-bootstrap intervals. "
           f"The dotted line is {THRESH}, at which the $N\\to\\infty$ width ratio is {FLOOR_R}. "
           f"(a) Whole range. The top rung of {len(dec)} of the {len(trees)} tree and forest ladders lies between {sg(min(tops))} and {sg(max(tops))}, and each of these peaks at a lower rung; "
           f"the boosted trees on gene expression stay above zero and change little (rungs {sg(gh.Vr_over_sigma2.min())} to {sg(gh.Vr_over_sigma2.max())}{', the two largest rungs identical' if same else ''}). "
           f"(b) Near the threshold. The largest interval upper end of any rung is {mx.ci_hi:.3f} ({mx.dataset.replace('_', ' ')}, {'boosted trees' if mx.learner == 'hgb' else mx.learner}, rung {mx.rung}), below {THRESH}; "
           f"the network ladder (top rung {mlp.Vr_over_sigma2.iloc[-1]:.3f}, interval {mlp.ci_lo.iloc[-1]:.3f} to {mlp.ci_hi.iloc[-1]:.3f}) and the gene-expression trees are the two that the pinned rule reads as flat. "
           f"The {len(dec)} declining ladders are the sweep's label, given after the curves were seen (the pinned rule had only flat and still rising); "
           "an out-of-fold fall below zero is the learner's cost of learning outweighing its signal, so it does not show that no $V_r$ lies beyond, and the floor is not shown converged. "
           f"The {nun} other pools have no covariates (no additive-in-$(f,X)$ row in the audit) and are not swept; the largest audit upper end among them is {ug.ci_hi:.3f} (pool {ug.dataset.replace('_', ' ')}, not the random forest). "
           "The ladders are a few learner families on five pools; they do not bound $\\rho$ for every learner.")
    open(os.path.join(out, "figa_capacity_caption.txt"), "w").write(cap + "\n")


if __name__ == "__main__":
    main()
