"""Shared loading and style for the figure/table generators.  Reads only experiment-repo's delivered files
(EXP/results/...); nothing is typed in by hand except the display order, names, colours and markers of the rules."""
import os, sys, subprocess, hashlib, json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TEXTWIDTH = 5.5            # inches, NeurIPS 2026 text width (paper-repo)
MIN_PT = 7.0               # smallest type in a placed figure (paper-repo)

# one colour + marker per rule, the same in every figure (categorical slots of the validated palette; marker and
# direct labels carry identity as well, since three slots are below 3:1 contrast on white)
RULES = ["mean", "geo", "median", "min", "borda", "wins", "condorcet"]          # main text
RULES_ALL = RULES + ["zmean", "pooled"]                                         # appendix adds these
NAME = {"mean": "mean", "geo": "geometric mean", "median": "median", "min": "min", "borda": "Borda (mean rank)",
        "wins": "win count", "condorcet": "Copeland", "zmean": "z-scored mean", "pooled": "pooled mean"}
COLOR = {"mean": "#2a78d6", "median": "#eb6834", "geo": "#1baf7a", "borda": "#e87ba4", "condorcet": "#6250d6",
         "wins": "#eda100", "min": "#e34948", "zmean": "#008300", "pooled": "#6b6a66"}
MARK = {"mean": "o", "geo": "s", "median": "^", "min": "v", "borda": "D", "wins": "P", "condorcet": "X",
        "zmean": "h", "pooled": "*"}
DSNAME = {"helm": "HELM-MMLU", "olb": "Open LLM Leaderboard"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

def style():
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
        "font.size": 7.5, "axes.labelsize": 7.5, "axes.titlesize": 7.5, "xtick.labelsize": MIN_PT,
        "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT, "axes.edgecolor": INK2, "axes.linewidth": 0.6,
        "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.labelcolor": INK,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.5, "axes.axisbelow": True, "lines.linewidth": 1.3, "lines.markersize": 4,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300})

def exp_dir():
    return sys.argv[1]

def res(exp, *p):
    return os.path.join(exp, "results", *p)

def provenance(exp, files):
    commit = subprocess.run(["git", "-C", exp, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    h = {f: hashlib.sha256(open(res(exp, f), "rb").read()).hexdigest() for f in files}
    return {"experiment_repo_commit": commit, "inputs_sha256": h}

def common_targets(main):
    """the common target set of the manifest: positions 2..31 of the mean ranking (30 models)."""
    return sorted(main[(main.rule == "mean") & main.init_rank.between(2, 31)].target)

def per_target(exp, ds, cap):
    """wide table over the common target set: cost / min_breadth per (target, rule); a (rule, target) pair with no row is
    that rule's own winner (cost 0, breadth 0).  Infeasible -> cost inf, breadth inf."""
    m = pd.read_csv(res(exp, f"main_{ds}_{cap}.csv"))
    T = common_targets(m)
    rules = sorted(m.rule.unique())
    cost = pd.DataFrame(index=T, columns=rules, dtype=float)
    br = cost.copy()
    for r in rules:
        d = m[m.rule == r].set_index("target")
        for t in T:
            if t in d.index:
                row = d.loc[t]
                feas = bool(row.feasible)
                cost.loc[t, r] = row.cost if feas else np.inf
                br.loc[t, r] = row.min_breadth if feas else np.inf
            else:
                cost.loc[t, r] = 0.0; br.loc[t, r] = 0.0
    return cost, br, m

def frontier_per_target(exp, ds, cap, grid):
    """dict rule -> array (targets x len(grid)) of the minimum cost using at most k tasks (inf: unreachable)."""
    cost, br, m = per_target(exp, ds, cap)
    f = pd.read_csv(res(exp, f"frontier_{ds}_{cap}.csv"))
    out = {}
    for r in cost.columns:
        fr = f[f.rule == r].set_index(["target", "k"]).cost
        A = np.full((len(cost), len(grid)), np.nan)
        for i, t in enumerate(cost.index):
            if cost.loc[t, r] == 0:
                A[i] = 0.0; continue
            for j, k in enumerate(grid):
                if k < br.loc[t, r]: A[i, j] = np.inf
                elif (t, k) in fr.index: A[i, j] = fr[(t, k)]
        out[r] = A
    return out, cost, br

def boot_median_ci(x, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    idx = rng.integers(0, len(x), (n, len(x)))
    med = np.median(x[idx], axis=1)
    return np.percentile(med, [2.5, 97.5])

def save(fig, outdir, name, meta):
    os.makedirs(outdir, exist_ok=True)
    fig.savefig(os.path.join(outdir, name + ".pdf"), bbox_inches="tight", pad_inches=0.02)
    json.dump(meta, open(os.path.join(outdir, name + ".json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))
