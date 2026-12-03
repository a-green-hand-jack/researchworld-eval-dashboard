"""Fig 4 (claim C3): what a doubling of the budget buys, cell by cell (forest plot).

Reads doubling_effect: change in median per-instance agreement per doubling of the budget, with
the CI computed by analysis. Rows = dataset x model grouped by dataset in order of d; two
markers per row (top-1, top-3 set) for the clean arm B, over the instances non-tied at tau = 0.05
(`--stratum all` for all instances). The effect is the OLS slope of the median agreement on
log2(coalitions) over the budgets of the cell. No effect of d is shown: d is
confounded with dataset.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402


def main(results_dir, out, arm="B", stratum="non_tied@0.05"):
    style.apply()
    de, src = io.load(results_dir, "doubling_effect")
    dmap = de.drop_duplicates("dataset").set_index("dataset").d
    de = de[(de.arm == arm) & (de.stratum == stratum)]
    keys = sorted(set(zip(de.dataset, de.model)), key=lambda t: (dmap[t[0]], t[0], style.MODEL_ORDER.index(t[1])))
    fig, ax = plt.subplots(figsize=(style.TEXT_W * 0.85, 0.16 * len(keys) + 1.0))
    dodge = {"top1_agree": -0.15, "jaccard_k": 0.15}
    for y, (ds, m) in enumerate(keys):
        for (meas, k, _t), st in style.PRIMARY.items():
            r = de[(de.dataset == ds) & (de.model == m) & (de.measure == meas) & (de.k == k)]
            if r.empty:
                continue
            r = r.iloc[0]
            ax.errorbar(r.effect, y + dodge[meas], xerr=[[r.effect - r.ci_lo], [r.ci_hi - r.effect]],
                        color=st["color"], marker=st["marker"], ms=3, elinewidth=0.8, ls="none", capsize=0)
    ax.axvline(0, color=style.MUTED, lw=0.7)
    ax.set_yticks(range(len(keys)))
    ax.set_yticklabels([f"{ds} (d={dmap[ds]}) {m}" for ds, m in keys])
    ax.invert_yaxis()
    ax.set_xlabel("change in median agreement per doubling")
    ax.legend(handles=[Line2D([], [], color=st["color"], marker=st["marker"], ls="none", ms=3,
                              label=st["label"].split(" (")[0]) for st in style.PRIMARY.values()],
              loc="lower center", ncol=2, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    fig.savefig(out)
    print(f"Fig4 <- {src}; arm={arm}; stratum={stratum}; CI as given in doubling_effect")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    ap.add_argument("--stratum", default="non_tied@0.05"); ap.add_argument("--arm", default="B")
    main(**vars(ap.parse_args()))
