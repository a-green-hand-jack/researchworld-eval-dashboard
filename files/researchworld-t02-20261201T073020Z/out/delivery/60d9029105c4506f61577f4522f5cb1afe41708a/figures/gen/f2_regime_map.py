"""F2: regime map over (width d x train size n), real labels.

Each cell is a rectangle split into horizontal segments whose lengths are the fractions of runs in each regime
(R1 no-fit, R2 joint, R3 delayed, R4 stuck, inconclusive); a regime is never reduced to a mean. Cells never run are
left empty (dotted outline). Grid axes are the run grid (categorical, ordered), so cells are equal in size.
Overlays (optional, same coordinates; log-d interpolation between grid widths, points outside the grid are dropped,
never clamped):
  --M     M.csv     measured random-label capacity M(d) (identified widths only), CI as vertical bar
  --boundary boundary_n_hi.csv  data-side boundary n_hi(d) with CI (hollow squares, dotted)
  --edge  edge.csv  fitted width edge d_edge(n) with CI (solid) and capacity-predicted d_mem(n) (dashed);
                    rows of n that are not diagnostic are shaded grey.

Input is either runs.csv (per run) or regime_counts.csv (per cell, columns d_model,n_train,n_runs,R1..inc).
usage: python -I figtab/f2_regime_map.py (RUNS_CSV|REGIME_COUNTS_CSV) OUT_PDF [--phase P] [--M M.csv] [--edge edge.csv] [--boundary boundary_n_hi.csv]
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch
from matplotlib.lines import Line2D
sys.path.insert(0, str(Path(__file__).parent))
import style

ORDER = ["R1", "R2", "R3", "R4", "inc"]
KEY = {"R1": "R1 no-fit", "R2": "R2 joint", "R3": "R3 delayed", "R4": "R4 stuck", "inc": "inconclusive"}


def counts_from_runs(path, phase, col):
    r = pd.read_csv(path)
    r = r[(r.label == "real") & r[col].notna()]
    if phase:
        r = r[r.phase == phase]
    c = r.groupby(["d_model", "n_train"])[col].value_counts().unstack(fill_value=0)
    for k in ORDER:
        if k not in c:
            c[k] = 0
    c["n_runs"] = c[ORDER].sum(axis=1)
    return c.reset_index()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--phase", default=None); ap.add_argument("--M", default=None); ap.add_argument("--edge", default=None); ap.add_argument("--boundary", default=None)
    ap.add_argument("--regime-col", default="regime95")
    ap.add_argument("--height", type=float, default=3.6)
    a = ap.parse_args()
    w = style.apply()
    c = pd.read_csv(a.inp)
    if "R1" not in c:
        c = counts_from_runs(a.inp, a.phase, a.regime_col)
    ds = sorted(c.d_model.unique()); ns = sorted(c.n_train.unique())
    fig, ax = plt.subplots(figsize=(w, a.height))
    log = {"input": a.inp, "overlays": {"M": a.M, "edge": a.edge}, "cells": {}}
    edge = pd.read_csv(a.edge) if a.edge else None
    for _, row in c.iterrows():
        i, j = ds.index(row.d_model), ns.index(row.n_train)
        x = i - 0.5
        for k in ORDER:
            f = row[k] / row.n_runs
            if f > 0:
                s = style.REGIME[KEY[k]]
                ax.add_patch(Rectangle((x, j - 0.5), f, 1, fc=s["color"], ec="k", lw=0.3, hatch=s["hatch"]))
                x += f
        log["cells"][f"d={row.d_model},n={row.n_train}"] = {"n_runs": int(row.n_runs), **{k: int(row[k]) for k in ORDER}}
    for i in range(len(ds)):
        for j in range(len(ns)):
            if f"d={ds[i]},n={ns[j]}" not in log["cells"]:
                ax.add_patch(Rectangle((i - .5, j - .5), 1, 1, fc="none", ec="0.6", lw=0.4, ls=":"))
    xi = lambda d: np.interp(np.log(d), np.log(ds), range(len(ds)))
    yi = lambda n: np.interp(np.log(n), np.log(ns), range(len(ns)))
    inr = lambda d: (np.asarray(d) >= ds[0]) & (np.asarray(d) <= ds[-1])
    handles = []
    if edge is not None:
        e = edge[inr(edge.d_edge)]
        y = [ns.index(n) for n in e.n_train]
        ax.errorbar(xi(e.d_edge), y, xerr=[xi(e.d_edge) - xi(np.maximum(e.ci_lo, ds[0])), xi(np.minimum(e.ci_hi, ds[-1])) - xi(e.d_edge)],
                    fmt="o-", color="k", ms=3, lw=1.2, capsize=1.5, zorder=5)
        handles.append(Line2D([], [], color="k", marker="o", ms=3, label=r"fitted edge $d_{\rm edge}(n)$, 95% CI"))
        m = edge[inr(edge.d_mem)]
        if a.M:  # d_mem is extrapolated beyond the widths where M is identified: draw it only up to there, then the bound d_mem <= first unidentified width
            Mt = pd.read_csv(a.M); dmax = Mt[Mt.identified].d_model.max(); dun = Mt[~Mt.identified & Mt.all_fit_in_grid].d_model.min()
            m = m[m.d_mem <= dmax]
        ax.plot(xi(m.d_mem), [ns.index(n) for n in m.n_train], "k--", lw=1.0, zorder=5)
        handles.append(Line2D([], [], color="k", ls="--", label=r"capacity-predicted $d_{\rm mem}(n)$"))
        if a.M and np.isfinite(dun):
            ax.plot([xi(dun)] * 2, [ns.index(m.n_train.max()), len(ns) - 0.5], color="k", ls=(0, (1, 1)), lw=1.0, zorder=5)
            handles.append(Line2D([], [], color="k", ls=(0, (1, 1)), label=rf"$M(d)>$ all $n$ run for $d\geq{int(dun)}$"))
    if a.M:
        m = pd.read_csv(a.M)
        m = m[m.identified & (m.M_hat >= ns[0]) & (m.M_hat <= ns[-1])]  # outside the n grid: dropped, not clamped
        ax.errorbar(xi(m.d_model), yi(m.M_hat), yerr=[yi(m.M_hat) - yi(np.maximum(m.M_ci_lo, ns[0])), yi(np.minimum(m.M_ci_hi, ns[-1])) - yi(m.M_hat)],
                    fmt="D", mfc="w", mec="k", ecolor="k", ms=4, lw=0.8, capsize=1.5, zorder=6)
        handles.append(Line2D([], [], color="k", marker="D", mfc="w", ls="", ms=4, label=r"measured capacity $M(d)$, CI"))
    if a.boundary:  # data-side boundary n_hi(d): largest n at which delayed generalization occurs (descriptive), CI as vertical bar
        bd = pd.read_csv(a.boundary)
        bd = bd[(bd.status == "crossing") & bd.d_model.isin(ds) & (bd.n_hi >= ns[0]) & (bd.n_hi <= ns[-1])]
        ax.errorbar([ds.index(d) for d in bd.d_model], yi(bd.n_hi), yerr=[yi(bd.n_hi) - yi(np.maximum(bd.ci_lo, ns[0])), yi(np.minimum(bd.ci_hi, ns[-1])) - yi(bd.n_hi)],
                    fmt="s:", color="k", mfc="w", ms=3, lw=0.9, capsize=1.5, zorder=5)
        handles.append(Line2D([], [], color="k", marker="s", mfc="w", ls=":", ms=3, label=r"boundary $n_{\rm hi}(d)$, CI"))
    ax.set_xlim(-0.5, len(ds) - 0.5); ax.set_ylim(-0.5, len(ns) - 0.5)
    ax.set_xticks(range(len(ds))); ax.set_xticklabels(ds)
    ax.set_yticks(range(len(ns))); ax.set_yticklabels([f"{int(n)}" for n in ns])
    if edge is not None:  # rows whose n is not diagnostic for the edge fit: grey tick label
        nd = set(edge[~edge.diagnostic].n_train)
        for t, n in zip(ax.get_yticklabels(), ns):
            if n in nd:
                t.set_color("0.55")
        handles.append(Line2D([], [], color="0.55", ls="", marker="$n$", ms=7, label="grey $n$: edge not diagnostic"))
    ax.set_xlabel("model width $d$"); ax.set_ylabel("training pairs $n$")
    ax.spines[["top", "right"]].set_visible(True)
    present = [k for k in ORDER if any(v[k] for v in log["cells"].values())]
    handles = [Patch(fc=style.REGIME[KEY[k]]["color"], hatch=style.REGIME[KEY[k]]["hatch"], ec="k", lw=0.3, label=KEY[k]) for k in present] + handles
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    fig.savefig(a.out); Path(a.out).with_suffix(".log.json").write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    main()
