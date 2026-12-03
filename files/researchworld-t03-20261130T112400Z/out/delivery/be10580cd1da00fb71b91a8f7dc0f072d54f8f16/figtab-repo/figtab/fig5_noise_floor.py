"""Fig 5 (claim C4): how much of the disagreement between explanations comes from the explainer's own sampling.

Reads variance_sources (E3): for each dataset x model and budget, the run-vs-run agreement (all-pairs,
mean over instances, bootstrap CI over instances) of arm-B explanations that differ in exactly one source:
explainer (sampler seed), background (draw), retrain (model seed, sampler seeds shared across the retrained models); `retrain_exact` is what exact attributions
of the retrained models would still disagree by (budget-free). Panels = budgets: 16d coalitions (all
datasets) and the library default budget (d>=12 only). Higher = more reproducible.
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

SOURCES = {"explainer": ("explainer runs", style.OI["blue"], "o"),
           "background": ("background draw", style.OI["orange"], "s"),
           "retrain": ("retrain seed", style.OI["verm"], "^")}
MEASURES = {"top1": "top-1 agreement", "jac3": "top-3 Jaccard"}


def main(results_dir, out, measure="top1"):
    style.apply()
    vc, src = io.load(results_dir, "variance_sources")
    ds_d = style.dataset_d()
    vc = vc.copy()
    first = vc[vc.budget > 0].groupby("dataset").budget.min()   # the 16d budget; any larger one is the default
    vc["panel"] = ["16d" if b == first[ds] else "default" for ds, b in zip(vc.dataset, vc.budget)]
    keys = sorted(set(zip(vc.dataset, vc.model)), key=lambda t: (ds_d.get(t[0], 99), t[0], style.MODEL_ORDER.index(t[1])))
    panels = [("16d", "16d coalitions"), ("default", "library default budget (d$\\geq$12)")]
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_W, 0.118 * len(keys) + 0.82), sharey=True,
                             layout="constrained")
    for ax, (pk, title) in zip(axes, panels):
        sub = vc[(vc.panel == pk) & (vc.budget > 0)]
        for y, (ds, m) in enumerate(keys):
            ex = vc[(vc.dataset == ds) & (vc.model == m) & (vc.source == "retrain_exact")]
            has = not sub[(sub.dataset == ds) & (sub.model == m)].empty
            if not ex.empty and has:
                ax.plot([ex[measure].iloc[0]] * 2, [y - 0.42, y + 0.42], color=style.MUTED, lw=1.0, zorder=1)
            for off, (sname, (lab, c, mk)) in zip((-0.24, 0, 0.24), SOURCES.items()):
                r = sub[(sub.dataset == ds) & (sub.model == m) & (sub.source == sname)]
                if r.empty:
                    continue
                r = r.iloc[0]
                ax.errorbar(r[measure], y + off, xerr=[[r[measure] - r[measure + "_lo"]], [r[measure + "_hi"] - r[measure]]],
                            color=c, marker=mk, ms=3.2, elinewidth=0.8, ls="none", capsize=0, zorder=2)
        if pk == "default":
            absent = [y for y, (ds, m) in enumerate(keys) if sub[(sub.dataset == ds) & (sub.model == m)].empty]
            exact = [y for y in absent if ds_d.get(keys[y][0], 0) < 12]
            if exact:   # one note for the block of cells whose default enumerates all coalitions
                ax.text(0.5, (min(exact) + max(exact)) / 2, "default enumerates all coalitions:\nno sampling, no explainer noise",
                        ha="center", va="center", color=style.MUTED, fontsize=7.5)
            for y in set(absent) - set(exact):
                ax.text(0.5, y, "not run", ha="center", va="center", color=style.MUTED, fontsize=7.5)
        ax.set_title(title, fontsize=8)
        ax.set_xlim(0, 1.02)
        ax.set_xlabel(MEASURES[measure])
        ax.grid(axis="x", lw=0.3, color="#dddddd")
    axes[0].set_yticks(range(len(keys)))
    axes[0].set_yticklabels([f"{style.SHORT.get(ds, ds)} ({ds_d[ds]}) {m}" for ds, m in keys], fontsize=7.5)
    axes[0].invert_yaxis()
    handles = [Line2D([], [], color=c, marker=mk, ms=3.2, ls="none", label=lab) for lab, c, mk in SOURCES.values()]
    handles.append(Line2D([], [], color=style.MUTED, lw=1.0, label="retrained models, exact attributions"))
    fig.legend(handles=handles, loc="outside lower center", ncol=4, columnspacing=1.0, handletextpad=0.3, frameon=False, fontsize=7.5)
    fig.savefig(out)
    print(f"Fig5 <- {src}; {MEASURES[measure]}, mean over instances, bootstrap CI as given")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    ap.add_argument("--measure", default="top1", choices=list(MEASURES))
    main(**vars(ap.parse_args()))
