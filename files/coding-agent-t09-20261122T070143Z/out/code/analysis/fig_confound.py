"""Fig: degree confounding of exposure features (E10) with the closed-form prediction (R4)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code"))
from common import *
import style; style.setup(); plt = style.plt
import theory, experiments as X
from nets import make_graph
from sim import Pop

GR = [("kinder_n4000_d20", dict(kind="er", n=4000, d=20), "ER"), ("kindba_n4000_d20", dict(kind="ba", n=4000, d=20), "BA"),
      ("kindegofb", dict(kind="egofb"), "ego-FB"), ("kindstanford3", dict(kind="stanford3"), "Stanford3")]
SIGS = [0.0, 0.15, 0.3, 0.6]

def predicted(gspec, mech, sig):
    out = []
    for inst in range(5):
        net = make_graph(gspec, inst if gspec["kind"] not in ("egofb", "stanford3") else 0)
        pop = Pop(net, mech, 1.0, inst, sig_deg=sig)
        out.append(theory.degree_confounding_bias(pop, 0.5))
    return float(np.mean(out))

def main(outdir):
    df = load("E10")
    s = aggregate(per_instance(df)); s.to_csv(os.path.join(RES, "tables", "E10_summary.csv"), index=False)
    rows = []
    fig, axes = plt.subplots(2, 4, figsize=(7.4, 3.4), sharex=True)
    spec = [("count", ["linc", "rich", "truefd"], "linc"), ("convex", ["truef", "truefd", "linf"], "truef")]
    for r, (mech, ests, pe) in enumerate(spec):
        for c, (g, gs, gl) in enumerate(GR):
            ax = axes[r, c]
            for e in ests:
                lab, col, mk, ls = style.EST_STYLE[e]
                t = s[(s.graph == g) & (s.mech == mech) & (s.est == e)].set_index("sig_deg")
                ax.errorbar(SIGS, [t.bias[x] for x in SIGS], yerr=[[t.bias[x] - t.bias_lo[x] for x in SIGS], [t.bias_hi[x] - t.bias[x] for x in SIGS]],
                            marker=mk, color=col, ls=ls, label=lab, ms=3.5, lw=1.1, capsize=1.5)
            pr = [predicted(gs, mech, x) for x in SIGS]
            ax.plot(SIGS, pr, color="k", ls=(0, (2, 2)), lw=1.0, label="theory (R4)")
            for x, p_ in zip(SIGS, pr):
                tt = s[(s.graph == g) & (s.mech == mech) & (s.est == pe) & (s.sig_deg == x)].iloc[0]
                rows.append(dict(graph=g, mech=mech, est=pe, sig_deg=x, bias=tt.bias, pred=p_))
            if r == 0: ax.set_title(gl)
            if c == 0: ax.set_ylabel(f"bias ({mech})")
            if r == 1: ax.set_xlabel("baseline degree effect $\\sigma_d$")
    h, l = axes[0, 0].get_legend_handles_labels(); h2, l2 = axes[1, 0].get_legend_handles_labels()
    seen = dict(zip(l, h)); seen.update(dict(zip(l2, h2)))
    fig.legend(list(seen.values()), list(seen.keys()), loc="lower center", ncol=6, frameon=False, bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout(); fig.savefig(os.path.join(outdir, "fig_confound.pdf"))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "tables", "E10_theory_check.csv"), index=False)
    print("saved confound")

if __name__ == "__main__":
    main(os.path.join(os.path.dirname(RES), "paper", "figs"))
