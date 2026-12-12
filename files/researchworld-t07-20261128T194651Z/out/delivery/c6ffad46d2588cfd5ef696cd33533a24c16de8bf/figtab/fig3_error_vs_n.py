"""Fig. 3 (claims C2, M): RMSE relative to the random-subset mean vs n, one panel per suite. Read from results/summary/units.parquet and
results/summary/reference_all_cells.csv (heads.py).
Usage: fig3_error_vs_n.py RESULTS_DIR OUT.pdf [protocol=topk] [mode=main|quartile]
  main:     one row (all test models), 5.5 x 2.65 in, legend below
  quartile: two rows (all test models / strongest quartile of test models), appendix"""
import sys, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style, heads

SHOW = ["reg_random", "aipw_published", "best_existing_all", "plugin_n", "aipw_crossfit", "twophase_uniform", "twophase_neyman_shared_a0.2"]
TITLE = {"openllm": "Open LLM", "helm": "HELM"}


def panel(ax, H, protocol, su, quart):
    for m in SHOW:
        c = H.curve(protocol, su, m, quart=quart)
        if c.empty: continue
        lab, col, mk, ls = style.style_of(m)
        ax.plot(c.n, c.ratio, color=col, marker=mk, ls=ls, label=lab, clip_on=True)
        ax.fill_between(c.n, c.lo, c.hi, color=col, alpha=0.15, lw=0)
    ax.axhline(1, color="k", lw=0.8); ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([25, 50, 100, 200]); ax.set_xticklabels(["25", "50", "100", "200"]); ax.minorticks_off()
    ax.set_yticks([0.5, 0.7, 1, 1.4, 2]); ax.set_yticklabels(["0.5", "0.7", "1", "1.4", "2"]); ax.set_ylim(0.45, 2.2)


def main(results, out, protocol="topk", mode="main", B=1000):
    style.apply(); H = heads.Heads(results, B=B)
    rows = [False] if mode == "main" else [False, True]
    fig, axs = plt.subplots(len(rows), 2, figsize=(style.COL, 2.45 if mode == "main" else 4.0), sharex=True, sharey=True, squeeze=False)
    for j, su in enumerate(["openllm", "helm"]):
        for i, quart in enumerate(rows):
            ax = axs[i, j]; panel(ax, H, protocol, su, quart)
            if i == 0:
                nb = H.headline(protocol, su, "plugin_n", "random_mean", (50,))["nb"]
                ax.set_title(f"{TITLE[su]} ({nb} benchmarks)")
            if i == len(rows) - 1: ax.set_xlabel("items run on the new model, $n$")
            ax.text(0.98, 0.04 if mode == "main" else 0.05, "random-subset mean = 1", transform=ax.transAxes, ha="right", va="bottom", fontsize=style.MIN_PT)
    for i, quart in enumerate(rows):
        axs[i, 0].set_ylabel("RMSE ratio" if mode == "main" else "RMSE ratio\n" + ("strongest quartile" if quart else "all test models"), fontsize=style.MIN_PT)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.02), columnspacing=1.0, handlelength=1.8)
    fig.tight_layout(rect=(0, 0.22 if mode == "main" else 0.15, 1, 1)); fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3], *(sys.argv[3:4] or ["topk"]), *(sys.argv[4:5] or ["main"]))
