"""Fig 3 (mechanism): (a) budget needed to reach the criterion vs d (within-dataset d-sweep), (b) per-instance flip
probability q3 vs gap/noise, (c) heavy tail of the per-instance q3 at the library default, (d) share of flips that are
near-ties.

Reads cell_metrics.csv, instance_metrics.csv, datasets.csv from RESULTS_DIR.
usage: fig3_mechanism.py RESULTS_DIR OUT_DIR [--partial]   (--partial: draw (a) from whatever sweep cells exist)
"""
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
from common import read_results, MODEL_KEY

RNG = np.random.default_rng(0)
CRIT = style.CRITERION_LINES[0]


def is_sweep(name):
    return "_d" in name and "_o" in name


def budget_to_criterion(s):
    """Evaluations at which the mean q3 first falls to the criterion, interpolated linearly in log10(evals).
    Returns (value, flag) with flag 0 reached inside the grid, +1 not reached (value = largest budget, a lower
    bound), -1 reached at the smallest budget (value = smallest budget, an upper bound)."""
    s = s.sort_values("evals")
    x = np.log10(s.evals.to_numpy()); y = s.q3.to_numpy()
    if y[0] <= CRIT:
        return 10 ** x[0], -1
    if (y > CRIT).all():
        return 10 ** x[-1], 1
    i = int(np.argmax(y <= CRIT))
    t = (y[i - 1] - CRIT) / (y[i - 1] - y[i])
    return 10 ** (x[i - 1] + t * (x[i] - x[i - 1])), 0


def panel_a(ax, cells, dsets, btc):
    sweep = cells[cells.dataset.map(is_sweep) & (cells.stratum == "pool")]
    # a within-dataset sweep needs at least two attribute counts with >= 10 instances per cell; otherwise (partial
    # d-sweep cells) draw the cross-dataset panel and say so
    if sweep[sweep.n_inst >= 10].d.nunique() < 2:
        sweep = sweep.iloc[0:0]
    full = cells[(cells.dataset == "german") & (cells.stratum == "pool")]
    sw = pd.concat([sweep, full.assign(order="full")]) if not sweep.empty else full
    if sweep.empty:
        return panel_a_cross(ax, btc)
    for est in ("E1", "E2"):
        for model in ("lr", "gbt", "mlp"):
            pts = []
            for (ds, ), g in sw[(sw.est == est) & (sw.model == model)].groupby(["dataset"]):
                if len(g) < 3:
                    continue
                v, fl = budget_to_criterion(g)
                pts.append((int(g.d.iloc[0]), v, fl))
            if not pts:
                continue
            pts = pd.DataFrame(pts, columns=["d", "v", "fl"])
            m = pts.groupby("d").v.mean()
            ax.plot(m.index, m.values, color=style.ESTIMATOR_COLOR[est], lw=0.8, alpha=0.6)
            for fl, mk in ((0, style.MODEL_MARKER[MODEL_KEY[model]]),):
                q = pts[pts.fl == fl]
                ax.plot(q.d, q.v, ls="", marker=mk, ms=4, mfc=style.ESTIMATOR_COLOR[est], mec="white", mew=0.4,
                        color=style.ESTIMATOR_COLOR[est])
            for fl, sym in ((1, "^"), (-1, "v")):
                q = pts[pts.fl == fl]
                ax.plot(q.d, q.v, ls="", marker=sym, ms=4, mfc="none", color=style.ESTIMATOR_COLOR[est])
    ax.set_yscale("log")
    ax.set_xlabel("attributes $d$")
    ax.set_ylabel("evaluations to reach $q_3 \\leq 0.05$")
    ax.set_title("(a) budget needed vs $d$", loc="left", fontsize=style.MIN_PT)


def panel_a_cross(ax, btc):
    """No d-sweep was run: budget-to-criterion of the cells of different datasets (analysis's budget_to_criterion.csv),
    d confounded with dataset. E1 only drawn at k=3 where reached; cells that did not reach the criterion are open
    triangles at the top edge."""
    b = btc[btc.est == "E1"]
    top = float(b.first_reliable_evals_k3.max()) * 1.8
    for model in ("lr", "gbt", "mlp"):
        g = b[b.model == model]
        mk = style.MODEL_MARKER[MODEL_KEY[model]]
        r = g[g.reached_k3]
        ax.plot(r.d, r.first_reliable_evals_k3, ls="", marker=mk, ms=4.5, mfc=style.ESTIMATOR_COLOR["E1"],
                mec="white", mew=0.4, color=style.ESTIMATOR_COLOR["E1"], label=MODEL_KEY[model].upper() if len(MODEL_KEY[model]) <= 3 else MODEL_KEY[model])
        u = g[~g.reached_k3]
        ax.plot(u.d, [top] * len(u), ls="", marker="^", ms=4.5, mfc="none", color=style.ESTIMATOR_COLOR["E1"])
    ax.plot([], [], ls="", marker="^", ms=4.5, mfc="none", color=style.ESTIMATOR_COLOR["E1"], label="not reached")
    ax.set_ylim(1.5e3, top * 1.6)
    ax.legend(loc="lower right", ncol=2, frameon=False, fontsize=style.MIN_PT - 1, columnspacing=0.8, handletextpad=0.2, borderaxespad=0.1,
              labelspacing=0.2)
    ax.set_yscale("log")
    ax.set_xlabel("attributes $d$ (one point per dataset, model)")
    ax.set_ylabel("evals to reach $q_3 \\leq 0.05$")
    ax.set_title("(a) budget vs $d$, across datasets", loc="left", fontsize=style.MIN_PT)


def boot_ci(x, stat, n=500):
    idx = RNG.integers(0, len(x), (n, len(x)))
    v = np.array([stat(x[i]) for i in idx])
    return np.percentile(v, [2.5, 97.5])


def panel_b(ax, inst):
    p = inst[(inst.stratum == "pool") & inst.est.isin(["E1", "E2"]) & ~inst.dataset.map(is_sweep)].dropna(subset=["z3_oracle"])
    p = p.assign(z3_oracle=p.z3_oracle.clip(lower=0.02))  # exact ties (gap 0) are drawn at the left edge
    edges = np.array([0, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 6.4, 1e9])
    for est in ("E1", "E2"):
        s = p[p.est == est]
        b = np.digitize(s.z3_oracle.to_numpy(), edges) - 1
        xs, ys, lo, hi = [], [], [], []
        for i in range(len(edges) - 1):
            v = s.q3.to_numpy()[b == i]
            if len(v) < 20:
                continue
            xs.append(np.exp(np.log(s.z3_oracle.to_numpy()[b == i]).mean())); ys.append(v.mean())
            l, h = boot_ci(v, np.mean); lo.append(l); hi.append(h)
        col = style.ESTIMATOR_COLOR[est]
        ax.fill_between(xs, lo, hi, color=col, alpha=0.2, lw=0)
        ax.plot(xs, ys, color=col, marker="o", ms=3.5, lw=1.0)
    for t in style.CRITERION_LINES:
        ax.axhline(t, color="0.7", lw=0.6)
    ax.set_xscale("log")
    ax.set_xlabel("reference gap / noise (SE) of the instance")
    ax.set_ylabel("$q_3$ (per instance, binned)")
    ax.set_title("(b) flips follow gap/noise", loc="left", fontsize=style.MIN_PT)


def default_rows(inst, est):
    """instances at the library-default budget (d >= 12 cells): E1d rows, or E1/E2 rows at the same n_coal."""
    p = inst[(inst.stratum == "pool") & (inst.d >= 12) & ~inst.dataset.map(is_sweep)]
    d_cells = p[p.est == "E1d"][["dataset", "model", "n_coal"]].drop_duplicates()
    if est == "E1d":
        return p[p.est == "E1d"]
    return p[p.est == est].merge(d_cells, on=["dataset", "model", "n_coal"])


def panel_c(ax, inst):
    for est, ls in (("E1", "-"), ("E1d", "--"), ("E2", "-")):
        q = np.sort(default_rows(inst, est).q3.to_numpy())
        if len(q) == 0:
            continue
        x = np.unique(q)
        surv = np.array([(q > v).mean() for v in x])
        col = style.ESTIMATOR_COLOR["E1" if est == "E1d" else est]
        ax.step(x, surv, where="post", color=col, ls=ls, lw=1.0)
    ax.set_yscale("log")
    ax.set_ylim(0.005, 1.0)
    ax.set_xlabel("per-instance $q_3$")
    ax.set_ylabel("share of instances above")
    ax.set_title("(c) heavy tail at the default", loc="left", fontsize=style.MIN_PT)


def panel_d(ax, inst):
    p = inst[(inst.stratum == "pool") & (inst.d >= 12) & ~inst.dataset.map(is_sweep) & inst.est.isin(["E1", "E2"])]
    for est in ("E1", "E2"):
        s = p[p.est == est]
        xs = s.groupby("bi").evals.median()
        for tol, ls, mk in ((5, "-", "o"), (10, "--", "s")):
            ys, lo, hi = [], [], []
            for bi, g in s.groupby("bi"):
                f, n = g.qref3.to_numpy(), g[f"qref3_neartie{tol}"].to_numpy()
                a = np.c_[n, f]
                r = a[:, 0].sum() / a[:, 1].sum() if a[:, 1].sum() > 0 else np.nan
                ys.append(r)
                lo_, hi_ = boot_ci(a, lambda z: z[:, 0].sum() / max(z[:, 1].sum(), 1e-12), 300)
                lo.append(lo_); hi.append(hi_)
            col = style.ESTIMATOR_COLOR[est]
            ax.plot(xs.values, ys, color=col, ls=ls, marker=mk, ms=3.5, mfc=col if tol == 5 else "white", lw=1.0)
            if tol == 5:
                ax.fill_between(xs.values, lo, hi, color=col, alpha=0.2, lw=0)
    ax.set_xscale("log")
    ax.set_ylim(0, 1)
    ax.set_xlabel("evaluations of $f$")
    ax.set_ylabel("share of flips that are near-ties")
    ax.set_title("(d) near-tie share of flips", loc="left", fontsize=style.MIN_PT)


def main(results_dir, out_dir, partial=False):
    style.apply()
    cells = read_results(results_dir, "cell_metrics.csv")
    inst = read_results(results_dir, "instance_metrics.csv")
    dsets = read_results(results_dir, "datasets.csv")
    btc = read_results(results_dir, "budget_to_criterion.csv")
    fig, axs = plt.subplots(2, 2, figsize=(style.TEXT_WIDTH_IN - 0.1, 4.6), gridspec_kw=dict(hspace=0.62, wspace=0.5))
    panel_a(axs[0, 0], cells, dsets, btc)
    panel_b(axs[0, 1], inst)
    panel_c(axs[1, 0], inst)
    panel_d(axs[1, 1], inst)
    h = [plt.Line2D([], [], color=style.ESTIMATOR_COLOR[e], lw=1.2) for e in ("E1", "E2")]
    h += [plt.Line2D([], [], color="0.3", ls="-"), plt.Line2D([], [], color="0.3", ls="--")]
    lab = [style.ESTIMATOR_LABEL["E1"], style.ESTIMATOR_LABEL["E2"], "row P / tolerance 5%", "row D (c) / tolerance 10% (d)"]
    fig.legend(h, lab, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.09))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "fig3_mechanism.pdf")
    style.save(fig, path)
    print("wrote", path)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0], a[1], "--partial" in sys.argv)
