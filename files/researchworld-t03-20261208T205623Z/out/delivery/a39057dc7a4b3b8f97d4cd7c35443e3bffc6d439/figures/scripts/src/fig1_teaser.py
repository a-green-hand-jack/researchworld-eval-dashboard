"""Fig 1 (teaser): one real instance, chosen by a rule fixed before looking.

Cell: German Credit x GBT (d = 20, the largest d among the sampled-regime cells; GBT is the least smooth model).
Instance: the median-q3 instance among the pool-stratum instances at the library-default budget as deployed (row D,
E1d), ranked by (q3, test_idx); the same instance is shown under E2 at the same budget (row P).
Panels (a, b): reference attribution (bars) and the 30 runs (dots; filled = the run's top-3 set equals the reference
top-3, open = it differs). (c): where the instance sits in the population of per-instance q3 (ECDF, pool stratum).

usage: fig1_teaser.py RESULTS_DIR OUT_DIR [dataset model]
"""
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
from common import read_results, DATASET_LABEL

K = 3


def top_set(phi, k=K):
    return frozenset(np.argsort(-np.abs(phi))[:k].tolist())


def main(results_dir, out_dir, dataset="german", model="gbt"):
    style.apply()
    inst = read_results(results_dir, "instance_metrics.csv")
    pool = inst[(inst.dataset == dataset) & (inst.model == model) & (inst.stratum == "pool")]
    rowd = pool[pool.est == "E1d"].sort_values(["q3", "test_idx"]).reset_index(drop=True)
    if rowd.empty:
        raise ValueError(f"no row-D instances for {dataset}/{model} yet")
    pick = rowd.iloc[(len(rowd) - 1) // 2]
    tid, ncoal = int(pick.test_idx), int(pick.n_coal)
    runs = pd.read_parquet(os.path.join(results_dir, "runs.parquet"),
                           filters=[("dataset", "==", dataset), ("model", "==", model), ("instance_id", "==", tid)])
    ref = pd.read_parquet(os.path.join(results_dir, "reference.parquet"),
                          filters=[("dataset", "==", dataset), ("model", "==", model), ("instance_id", "==", tid)]).iloc[0]
    names = read_results(results_dir, "attribute_names.csv")
    names = names[(names.dataset == dataset) & (names.model == model)].attribute_names.iloc[0].split(";")
    phi_ref = np.asarray(ref.exact) if ref.exact is not None else 0.5 * (np.asarray(ref.e1_ref65536_run0) + np.asarray(ref.e1_ref65536_run1))
    order = np.argsort(-np.abs(phi_ref))
    ref_top = top_set(phi_ref)

    fig = plt.figure(figsize=(style.TEXT_WIDTH_IN, 3.1))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.0, 0.8], left=0.2, right=0.99, top=0.9, bottom=0.2, wspace=0.12)
    conds = [("E1d", "num_features(10)", f"(a) as deployed (row D)"), ("E2", "False", "(b) E2, same budget")]
    stats = {}
    for j, (est, l1, title) in enumerate(conds):
        ax = fig.add_subplot(gs[0, j])
        r = runs[(runs.estimator == ("E1" if est == "E1d" else est)) & (runs.l1_reg == l1) & (runs.budget_coalitions == ncoal)]
        if len(r) == 0:
            raise ValueError(f"no runs for {est} at {ncoal} coalitions")
        P = np.stack(r.sort_values("run").phi.to_numpy())
        y = np.arange(len(order))[::-1]
        ax.barh(y, phi_ref[order], color="0.82", height=0.7, label="reference")
        same = np.array([top_set(p) == ref_top for p in P])
        for rr, p in enumerate(P):
            ax.plot(p[order], y + (rr - len(P) / 2) * 0.018, ls="", marker="o", ms=2.2, alpha=0.8,
                    color=style.ESTIMATOR_COLOR["E2" if est == "E2" else "E1"], mfc=(style.ESTIMATOR_COLOR["E2" if est == "E2" else "E1"] if same[rr] else "white"), mew=0.6)
        for rank in range(K):
            ax.axhline(y[rank], color="0.6", lw=0.4, zorder=0)
        ax.axvline(0, color="0.3", lw=0.5)
        ax.set_yticks(y if j == 0 else [])
        if j == 0:
            ax.set_yticklabels([names[i] for i in order], fontsize=style.MIN_PT)
        # q3 of this instance: from the instance table, same estimator and budget
        q = inst[(inst.dataset == dataset) & (inst.model == model) & (inst.test_idx == tid) & (inst.n_coal == ncoal) & (inst.est == est)].q3.iloc[0]
        stats[est] = q
        ax.set_title(f"{title}\n$q_3$ = {q:.2f}\n{int(same.sum())}/{len(P)} runs match", loc="left", fontsize=style.MIN_PT)
        ax.set_xlabel("attribution $\\phi$ (P(1))")
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(3))
    ax = fig.add_subplot(gs[0, 2])
    for est, ls in (("E1d", "--"), ("E2", "-")):
        pop = pool[(pool.est == est) & (pool.n_coal == ncoal)].q3.to_numpy()
        x = np.sort(pop)
        ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=style.ESTIMATOR_COLOR["E2" if est == "E2" else "E1"], ls=ls, lw=1.0)
        ax.plot([stats[est]], [(pop <= stats[est]).mean()], marker="o", ms=4.5, mfc="white", mec="k", mew=1.0, ls="")
    ax.set_xlabel("per-instance $q_3$")
    ax.set_ylabel("share of instances")
    ax.yaxis.set_label_position("right"); ax.yaxis.tick_right()
    ax.set_title("(c) in the population", loc="left", fontsize=style.MIN_PT)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "fig1_teaser.pdf")
    style.save(fig, path)
    print("wrote", path, "instance", tid, "cell", dataset, model, "n_row_D_instances", len(rowd))


if __name__ == "__main__":
    main(*sys.argv[1:5])
