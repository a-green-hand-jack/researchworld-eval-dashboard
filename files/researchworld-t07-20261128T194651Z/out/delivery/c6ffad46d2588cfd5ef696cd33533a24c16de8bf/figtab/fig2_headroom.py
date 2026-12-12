"""Fig. 2 (claim G and the explanation of C2): (a) headroom ratios per benchmark, source-derived vs oracle, with the gate threshold;
(b) source-derived residual variance v vs the test model's true residual variance by item-difficulty quintile.
Usage: fig2_headroom.py RESULTS_DIR OUT.pdf [tau=1.2]"""
import sys, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style, heads

PROT = {"topk": ("top-k", "#D55E00"), "family": ("family", "#0072B2")}

def panel_a(ax, G, tau, protocol="topk"):
    g = G[(G.protocol == protocol) & (G.variant == "default") & (G.predictor == "auto") & (G.n1_frac == 0.5)]
    r0 = g[(g.kind == "source_lomo") & (g.n == 0)].set_index("benchmark").ratio
    pos, y = {}, 0   # one group per suite (OpenLLM first, top of the panel), sorted by the gate ratio within it
    for su in ("helm", "openllm"):
        for bm in sorted([b for b in r0.index if heads.suite_of(b) == su], key=lambda b: r0[b]): pos[bm] = y; y += 1
        y += 1.1
    for kind, off, c, mk, lab in (("source_lomo", -0.17, "#000000", "o", "source-derived v (the gate)"), ("oracle", 0.17, "#009E73", "D", "oracle (new models' residuals)")):
        k = g[g.kind == kind]
        for first, (bm, i) in enumerate(pos.items()):
            r = k[k.benchmark == bm]
            if r.empty: continue
            pt = r[r.n == 0].ratio.iloc[0]; rng_ = r[r.n > 0].ratio
            ax.plot([rng_.min(), rng_.max()], [i + off] * 2, color=c, lw=1.0, alpha=0.7)
            ax.plot(pt, i + off, marker=mk, color=c, ms=4, ls="none", label=lab if first == 0 else None)
    ax.axvline(tau, color="k", ls="--", lw=0.9); ax.axvline(1, color="#999999", lw=0.8)
    ax.set_xscale("log"); ax.set_xticks([1, 2, 4, 8]); ax.set_xticklabels(["1", "2", "4", "8"]); ax.minorticks_off()
    ax.set_yticks(list(pos.values())); ax.set_yticklabels(["Open LLM MATH" if b == "openllm_math" else "HELM MATH" if b == "math" else b for b in pos], fontsize=style.MIN_PT)
    ax.set_xlabel("Var(uniform) / Var(Neyman)"); ax.grid(axis="y", alpha=0)
    ax.text(tau, -1.1, f" $\\tau$={tau}", fontsize=style.MIN_PT, va="center"); ax.set_ylim(-1.5, y - 0.5)
    for su, lab in (("helm", "HELM"), ("openllm", "Open LLM")):
        ys = [i for b, i in pos.items() if heads.suite_of(b) == su]
        ax.text(0.02, max(ys) + 0.95, lab, transform=ax.get_yaxis_transform(), fontsize=style.MIN_PT, fontweight="bold", va="center", ha="left", bbox=dict(fc="white", ec="none", pad=0.8), zorder=5)

def panel_b(ax, D, suite):
    """Within a benchmark each curve is rescaled to sum to 1 over the five difficulty fifths, so only where the variance sits (what decides pi) is
    compared, not its level; the line is the mean over the suite's benchmarks. difficulty_bin 0 is the HARDEST fifth (items ranked by ascending
    source accuracy, code/bpred/core.py), so the axis runs from hardest to easiest."""
    D = D[(D.variant == "default") & (D.predictor == "auto") & (D.n1_frac == 0.5)]
    for p, (lab, c) in PROT.items():
        s = D[(D.protocol == p) & D.benchmark.map(lambda b: heads.suite_of(b) == suite)]
        if s.empty: continue
        for col, ls, nm, mk in (("v_source", "-", "source models", "o"), ("v_true", "--", "new models", "s")):
            per = s.groupby(["benchmark", "difficulty_bin"])[col].mean().unstack()
            per = per.div(per.sum(axis=1), axis=0)
            m = per.mean(axis=0); ax.plot(m.index + 1, m.values, color=c, ls=ls, lw=1.6, marker=mk, ms=3.5, label=f"{lab}, {nm}")
    ax.set_xticks(range(1, 6)); ax.set_xticklabels(["hard", "2", "3", "4", "easy"]); ax.set_ylim(0, 0.62)
    ax.set_xlabel("item difficulty fifth")

def main(res, out, tau=1.2):
    style.apply()
    G = pd.read_parquet(f"{res}/gate.parquet"); D = pd.read_parquet(f"{res}/diag_v.parquet")
    fig = plt.figure(figsize=(style.COL - 0.4, 2.65))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.5, 1, 1], wspace=0.35, left=0.17, right=0.99, top=0.9, bottom=0.3)
    a = fig.add_subplot(gs[0]); b1 = fig.add_subplot(gs[1]); b2 = fig.add_subplot(gs[2], sharey=b1)
    panel_a(a, G, tau)
    panel_b(b1, D, "helm"); panel_b(b2, D, "openllm"); b2.tick_params(labelleft=False)
    b1.set_ylabel("share of residual variance")
    a.set_title("(a) top-k", loc="left"); b1.set_title("(b) HELM", loc="left"); b2.set_title("Open LLM", loc="left")
    h, l = a.get_legend_handles_labels(); a.legend(h, l, loc="upper left", frameon=False, bbox_to_anchor=(-0.6, -0.2), handletextpad=0.3)
    h, l = b1.get_legend_handles_labels(); fig.legend(h, l, loc="upper left", frameon=False, bbox_to_anchor=(0.47, 0.19), ncol=2, columnspacing=1.0, handlelength=2.0)
    fig.savefig(out)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *(float(x) for x in sys.argv[3:4]))
