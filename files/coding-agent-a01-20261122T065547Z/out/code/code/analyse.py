"""Build every table and figure of the paper from results/*.csv.  python -I code/analyse.py"""
import json, os, sys, itertools
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from alib import *

FIG = os.path.join(ROOT, "paper", "figs")
TAB = os.path.join(ROOT, "paper", "tables")
OUT = os.path.join(RES, "tables")
for d in (FIG, TAB, OUT):
    os.makedirs(d, exist_ok=True)
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
                     "axes.edgecolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e",
                     "axes.labelcolor": "#0b0b0b", "text.color": "#0b0b0b", "grid.color": "#e6e5e0", "grid.linewidth": 0.5,
                     "lines.linewidth": 1.4, "lines.markersize": 4.5, "pdf.fonttype": 42, "figure.dpi": 150,
                     "legend.frameon": False, "legend.fontsize": 7})

BOARDS = dict(helm=("helm_add.csv", "HELM MMLU (79 models, 57 subjects)", 57),
              oll6=("oll6_add.csv", "Open LLM Leaderboard v2 (4497 models, 6 benchmarks)", 6),
              oll6off=("oll6off_add.csv", "OLL v2, official providers", 6),
              oll37=("oll37_add.csv", "OLL v2 sub-tasks (4469 models, 37 sub-tasks)", 37))
BN = dict(helm="Helm", oll6="Ollsix", oll6off="Olloff", oll37="Ollfine")
RN = dict(mean="Mean", zmean="Zmean", median="Median", q25="Qlow", q75="Qup", min="Min", max="Max", borda="Borda", plurality="Plur", copeland="Cope")
GN = {2.0: "Two", 5.0: "Five", 10.0: "Ten", 20.0: "Twenty", np.inf: "Inf"}
BKL = "ABCDE"
RULES_TAB = ["mean", "zmean", "median", "q25", "q75", "min", "max", "borda", "plurality", "copeland"]
checks = {}
D = {}
for b, (f, lab, m) in BOARDS.items():
    if not os.path.exists(os.path.join(RES, f)):
        print("missing", f)
        continue
    df, meta = load(f)
    if b == "oll6" and os.path.exists(os.path.join(RES, "oll6_add_deep.csv")):
        deep, _ = load("oll6_add_deep.csv")
        df = pd.concat([df, deep], ignore_index=True)
        df = df.drop_duplicates(["target", "rule", "measure", "gain", "param"])
    df["m"] = m
    df["board"] = b
    D[b] = df
    if b == "oll6":
        checks[f] = check_integrity(df[~df.rule.isin(["borda", "plurality"]) | True], meta, f) if False else None
    try:
        checks[f] = check_integrity(df, meta, f)
    except AssertionError as e:   # oll6 merges targets of different rule sets -> check cardinal / ordinal separately
        checks[f] = {"error": str(e)}
        for kind, rules in (("cardinal", CARD), ("ordinal", ORD)):
            sub = df[df.rule.isin(rules)]
            checks[f][kind] = check_integrity(sub, meta, f + ":" + kind)


def native_rule(b):
    return "borda" if b == "helm" else "mean"


def common_targets(df, b):
    """targets on which *all* rules were solved (like-for-like comparison)."""
    s = df.groupby("target").rule.nunique()
    return s[s == df.rule.nunique()].index


def bucketize(df, b):
    nmax = int(df.native_rank.max())
    lab = {}
    for lo, hi in BUCKETS[b]:
        if lo > nmax:
            continue
        lab[(lo, hi)] = bucket_label(lo, hi, nmax)
    out = np.full(len(df), "", dtype=object)
    for (lo, hi), l in lab.items():
        out[(df.native_rank.values >= lo) & (df.native_rank.values <= hi)] = l
    df = df.copy()
    df["bucket"] = out
    return df, list(lab.values())


def summarise(b):
    df = D[b]
    ct = common_targets(df, b)
    df = df[df.target.isin(ct)]
    df, labs = bucketize(df, b)
    m = df.m.iloc[0]
    rows = []
    for (rule, meas, pn, bk), g in df.groupby(["rule", "measure", df["pnum"].fillna(-1), "bucket"]):
        if bk == "":
            continue
        v = g.value.values
        if meas in ("cost", "cost2"):
            x = v / m if meas == "cost" else v / m          # per-task averages (cost2: mean squared gain per task)
            x = x[np.isfinite(x)]
            med, lo, hi = boot_ci(x, seed=1)
            rows.append(dict(board=b, rule=rule, measure=meas, param=np.nan, bucket=bk, n=len(v), med=med, lo=lo, hi=hi,
                             feas=float(np.isfinite(v).mean())))
        else:
            fin = np.isfinite(v)
            xx = np.where(fin, v, np.inf)
            med, lo, hi = boot_ci(xx, seed=2)               # infeasible counted as "never"
            medf = float(np.median(v[fin])) if fin.any() else np.nan
            rows.append(dict(board=b, rule=rule, measure="count", param=pn, bucket=bk, n=len(v), med=med, lo=lo, hi=hi,
                             feas=float(fin.mean()), med_feasible=medf))
    return pd.DataFrame(rows), labs


SUMM, LABS = {}, {}
for b in D:
    SUMM[b], LABS[b] = summarise(b)
    SUMM[b].to_csv(os.path.join(OUT, f"summary_{b}.csv"), index=False)
    print(b, "targets (all rules):", len(common_targets(D[b], b)), "of", D[b].target.nunique())

json.dump(checks, open(os.path.join(RES, "checks.json"), "w"), indent=1, default=str)
print(json.dumps(checks, indent=1, default=str)[:3000])


# =========================================================================================
# helpers for macros / formatting
# =========================================================================================
NUM = {}


def mac(name, val):
    NUM[name] = val


def pct(x):
    return f"{100 * x:.0f}\\%"


def fmt(x, nd=None):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    if np.isinf(x):
        return r"$\infty$"
    ax = abs(x)
    if ax >= 100:
        return f"{x:.0f}"
    if ax >= 10:
        return f"{x:.1f}"
    if ax >= 1:
        return f"{x:.2f}"
    if ax >= 0.1:
        return f"{x:.2f}"
    if ax >= 0.01:
        return f"{x:.3f}"
    if ax == 0:
        return "0"
    return f"{x:.4f}"


def fmtk(x):
    if np.isinf(x):
        return r"$\infty$"
    return f"{x:.1f}".rstrip("0").rstrip(".") if x != int(x) else f"{int(x)}"


def tex_escape(s):
    return s.replace("_", r"\_").replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")


def short_name(s, n=34):
    s = s.replace("Instruct Turbo", "Instr. Turbo")
    return s if len(s) <= n else s[: n - 1] + "…"


def get(b, rule, measure, bucket, col="med", param=np.nan):
    s = SUMM[b]
    q = s[(s.rule == rule) & (s.measure == measure) & (s.bucket == bucket)]
    if measure == "count":
        q = q[q.param == param]
    if len(q) == 0:
        return np.nan
    return float(q[col].iloc[0])


def savefig(fig, name):
    fig.savefig(os.path.join(FIG, name + ".pdf"), bbox_inches="tight")
    plt.close(fig)


# =========================================================================================
# 1. leaders
# =========================================================================================
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_board as rb
from lbgame.core import agg_scores, ALL_RULES as _ALL

BOARD_OBJ = {}


def board_obj(b):
    if b not in BOARD_OBJ:
        BOARD_OBJ[b] = rb.load_board(b)
    return BOARD_OBJ[b]


def leaders_table():
    rows = []
    for b in D:
        B, native, _ = board_obj(b)
        for rule in _ALL:
            a = agg_scores(B.S, rule, B.zw)
            top = a.max()
            tied = np.where(a >= top - 1e-9)[0]
            srt = np.sort(a)[::-1]
            rows.append(dict(board=b, rule=rule, leader=" / ".join(B.names[i] for i in tied), n_tied=len(tied),
                             top=float(top), second=float(srt[len(tied)]) if len(tied) < len(a) else np.nan))
    L = pd.DataFrame(rows)
    L.to_csv(os.path.join(OUT, "leaders.csv"), index=False)
    for b in L.board.unique():
        mac(f"Leaders{BN[b]}", int(L[L.board == b].leader.nunique()))
    return L


LEAD = leaders_table() if D else None
print(LEAD[["board", "rule", "leader", "n_tied"]].to_string())


def tab_leaders():
    boards = [b for b in ("helm", "oll6", "oll6off") if b in D]
    lines = [r"\begin{tabular}{l" + "l" * len(boards) + "}", r"\toprule",
             " & ".join(["rule"] + [BOARDS[b][1].split(" (")[0] + (" (official)" if b == "oll6off" else "") for b in boards]) + r" \\", r"\midrule"]
    for rule in RULES_TAB:
        cells = []
        for b in boards:
            q = LEAD[(LEAD.board == b) & (LEAD.rule == rule)].iloc[0]
            first = q.leader.split(" / ")[0]
            cells.append(tex_escape(short_name(first, 30)) + (f" (+{int(q.n_tied) - 1} tied)" if q.n_tied > 1 else ""))
        lines.append(RULE_NAME[rule] + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, "tab_leaders.tex"), "w").write("\n".join(lines))


tab_leaders()


# =========================================================================================
# 2. main tables (LaTeX tabulars, generated)
# =========================================================================================


def tab_cost(boards, measure="cost", with_ci=False, fname="tab_cost", skip=("q25",)):
    """rows: rules; column blocks: boards x buckets; entries: median over targets of C*/m."""
    cols = []
    for b in boards:
        if b in SUMM:
            cols += [(b, bk) for bk in LABS[b]]
    head1 = " & ".join([""] + [f"\\multicolumn{{{len(LABS[b])}}}{{c}}{{{BOARDS[b][1].split(' (')[0]}}}" for b in boards if b in SUMM])
    head2 = " & ".join(["rule"] + [bk.replace("--", "--") for _, bk in cols])
    lines = [r"\begin{tabular}{l" + "r" * len(cols) + "}", r"\toprule", head1 + r" \\", head2 + r" \\", r"\midrule"]
    for r in RULES_TAB:
        if r in skip:
            continue
        if r == "borda":
            lines.append(r"\midrule")
        cells = []
        for b, bk in cols:
            v = get(b, r, measure, bk)
            if with_ci:
                lo, hi = get(b, r, measure, bk, "lo"), get(b, r, measure, bk, "hi")
                cells.append(f"{fmt(v)} [{fmt(lo)}, {fmt(hi)}]")
            else:
                cells.append(fmt(v))
        lines.append(RULE_NAME[r] + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, fname + ".tex"), "w").write("\n".join(lines))


def tab_count(b, params=(np.inf, 5.0), buckets=None, fname=None, skip=("q25",)):
    """entries: median breadth over targets (infeasible = never) / share of targets that can reach first place."""
    buckets = buckets or LABS[b][:3]
    cols = [(p, bk) for p in params for bk in buckets]
    def gl(p):
        return "$g=\\infty$" if np.isinf(p) else "$g=%g$" % p
    head1 = " & ".join([""] + ["\\multicolumn{%d}{c}{%s}" % (len(buckets), gl(p)) for p in params])
    head2 = " & ".join(["rule"] + [bk for _, bk in cols])
    lines = [r"\begin{tabular}{l" + "r" * len(cols) + "}", r"\toprule", head1 + r" \\", head2 + r" \\", r"\midrule"]
    for r in RULES_TAB:
        if r in skip:
            continue
        if r == "borda":
            lines.append(r"\midrule")
        cells = []
        for p, bk in cols:
            v = get(b, r, "count", bk, "med", p)
            f = get(b, r, "count", bk, "feas", p)
            vf = get(b, r, "count", bk, "med_feasible", p)
            if np.isinf(p):
                cells.append(fmtk(v))
            else:
                cells.append(f"{fmtk(v)}" + ("" if f >= 0.5 else "") + f" ({f:.2f})")
        lines.append(RULE_NAME[r] + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, fname or f"tab_count_{b}.tex"), "w").write("\n".join(lines))


for _b in ("oll6", "oll6off", "oll37"):
    if _b in D:
        tab_cost([_b], "cost", fname=f"tab_cost_{_b}")
        tab_cost([_b], "cost", with_ci=True, fname=f"tab_cost_{_b}_ci")
        tab_cost([_b], "cost2", fname=f"tab_cost2_{_b}")
        tab_count(_b, params=(np.inf, 10.0, 5.0))
MAINSKIP = ("q25", "max")
if "helm" in D and "oll6" in D:
    tab_cost(["helm", "oll6"], "cost", fname="tab_cost_main", skip=MAINSKIP)
    tab_cost(["helm", "oll6"], "cost2", fname="tab_cost2_main", skip=MAINSKIP)
if "helm" in D:
    tab_count("helm", params=(np.inf, 5.0), fname="tab_count_main", skip=MAINSKIP)
    tab_cost(["helm"], "cost", fname="tab_cost_helm")
    tab_cost(["helm"], "cost2", fname="tab_cost2_helm")
    tab_cost(["helm"], "cost", with_ci=True, fname="tab_cost_helm_ci")
    tab_count("helm", params=(np.inf, 10.0, 5.0))


# =========================================================================================
# 3. figures
# =========================================================================================
def rule_lines(ax, rules=MAIN):
    pass


from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter


def plain_log_ticks(ax, xticks=None, yticks=None):
    if xticks is not None:
        ax.xaxis.set_major_locator(FixedLocator(xticks)); ax.xaxis.set_minor_formatter(NullFormatter())
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    if yticks is not None:
        ax.yaxis.set_major_locator(FixedLocator(yticks)); ax.yaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))


def fig_frontier(name="helm", ranks=(2, 5, 10, 20), fname="fig_frontier_helm"):
    f = os.path.join(RES, f"frontier_{name}.csv")
    if not os.path.exists(f):
        return
    F = pd.read_csv(f)
    nr = len(ranks)
    fig, axes = plt.subplots(1, nr, figsize=(7.0, 2.2))
    m = BOARDS[name][2]
    for ax, r in zip(axes, ranks):
        q = F[F.native_rank == r]
        for rule in MAIN:
            z = q[q.rule == rule].sort_values("g")
            ok = np.isfinite(z.k.values)
            ax.plot(z.g.values[ok], z.k.values[ok], color=COLOR[rule], ls=LS[rule], marker=MK[rule], ms=3, label=RULE_NAME[rule], lw=1.1)
        ax.set_xscale("log"); ax.set_yscale("log")
        ymax = m
        yt = [t for t in (1, 2, 5, 10, 20, 50) if t <= ymax]
        plain_log_ticks(ax, [0.5, 1, 2, 5, 10, 20, 50, 100] if name == "helm" else [1, 2, 5, 10, 20, 50, 100], yt)
        ax.set_ylim(0.8, ymax * 1.05)
        ax.set_title(f"target at native rank {r}", fontsize=7.5)
        ax.grid(True, axis="y")
        ax.tick_params(axis="x", labelsize=6.5)
    axes[0].set_ylabel("min. number of tasks $k^*$")
    fig.supxlabel("per-task gain budget $g$ (score points); a line starts where first place becomes reachable", fontsize=7.5, y=0.0)
    axes[0].legend(ncol=1, loc="upper right", fontsize=5.8, handlelength=2.0, borderaxespad=0.1, labelspacing=0.25)
    fig.tight_layout(w_pad=0.6, rect=(0, 0.04, 1, 1))
    savefig(fig, fname)


def fig_breadth_cost(fname="fig_breadth_cost"):
    panels = [("helm", "6--15", "HELM MMLU, native ranks 6–15"), ("oll6", "6--20", "OLL v2 (6 benchmarks), ranks 6–20")]
    panels = [p for p in panels if p[0] in SUMM]
    if not panels:
        return
    fig, axes = plt.subplots(1, len(panels), figsize=(3.4 * len(panels), 2.6))
    axes = np.atleast_1d(axes)
    for ax, (b, bk, title) in zip(axes, panels):
        for rule in RULES_TAB:
            if rule in ("q25",):
                continue
            x = get(b, rule, "count", bk, "med", np.inf)
            y = get(b, rule, "cost", bk)
            if not (np.isfinite(x) and np.isfinite(y)):
                continue
            ax.scatter([x], [y], color=COLOR[rule], marker=MK[rule], s=26, zorder=3)
            ax.annotate(RULE_NAME[rule].replace("Mean z-score", "z-mean").replace("Upper quartile", "Q75"), (x, y), fontsize=6.3,
                        xytext=(3, 3), textcoords="offset points")
        ax.set_xscale("log"); ax.set_yscale("log")
        plain_log_ticks(ax, [1, 2, 5, 10, 20, 50])
        ax.set_xlabel("breadth with unbounded gains, $k^*(\\infty)$ (tasks)")
        ax.set_title(title, fontsize=7.5)
        ax.grid(True)
    axes[0].set_ylabel("total gain per task, $C^*/m$ (points)")
    fig.tight_layout()
    savefig(fig, fname)


if "helm" in D:
    fig_frontier("helm", (2, 5, 10, 20), "fig_frontier_helm")
fig_frontier("oll6off", (2, 5, 10, 20), "fig_frontier_oll6off")
fig_breadth_cost()


# =========================================================================================
# 4. synthetic factor-model boards
# =========================================================================================
def synthetic_analysis():
    f = os.path.join(RES, "synthetic.csv")
    if not os.path.exists(f):
        return None
    S, meta = load("synthetic.csv")
    assert S.verified.all()
    S["param"] = S["param"].fillna("")
    keys = ["m", "rho", "rep", "tgt_rank", "rule", "measure", "param"]
    assert not S.duplicated(keys).any()
    exp = len(S.m.unique()) * len(S.rho.unique()) * S.rep.nunique() * len(S.tgt_rank.unique())
    assert S.groupby(["rule", "measure", "param"]).size().eq(exp).all(), "incomplete synthetic grid"
    rows = []
    for (m, rho, tr, rule, meas, pn), g in S.groupby(["m", "rho", "tgt_rank", "rule", "measure", "pnum"], dropna=False):
        v = g.value.values
        if meas == "count":
            x = np.where(np.isfinite(v), v, np.inf) / m
            med, lo, hi = boot_ci(x, seed=3)
            rows.append(dict(m=m, rho=rho, tgt_rank=tr, rule=rule, measure=meas, param=pn, med=med, lo=lo, hi=hi,
                             feas=float(np.isfinite(v).mean()), n=len(v)))
        else:
            x = (v / m)[np.isfinite(v)]
            med, lo, hi = boot_ci(x, seed=3)
            rows.append(dict(m=m, rho=rho, tgt_rank=tr, rule=rule, measure=meas, param=np.nan, med=med, lo=lo, hi=hi,
                             feas=float(np.isfinite(v).mean()), n=len(v)))
    Y = pd.DataFrame(rows)
    Y.to_csv(os.path.join(OUT, "synthetic_summary.csv"), index=False)
    return Y


def synthetic_ratios():
    f = os.path.join(RES, "synthetic.csv")
    if not os.path.exists(f):
        return None
    S, meta = load("synthetic.csv")
    c = S[S.measure == "cost"].pivot_table(index=["m", "rho", "rep", "tgt_rank"], columns="rule", values="value", aggfunc="first")
    assert (c["mean"] > 0).all()
    k5 = S[(S.measure == "count") & (S.pnum == 5.0)].pivot_table(index=["m", "rho", "rep", "tgt_rank"], columns="rule", values="value", aggfunc="first")
    rows = []
    rng = np.random.default_rng(11)
    for (m, rho, tr), g in c.groupby(level=["m", "rho", "tgt_rank"]):
        gk = k5.loc[g.index]
        for rule in RULES_TAB:
            ratio = (g[rule] / g["mean"]).values
            ratio = ratio[np.isfinite(ratio)]
            med, lo, hi = boot_ci(ratio, seed=4) if len(ratio) else (np.nan,) * 3
            share = float(np.mean(g[rule].values < g["mean"].values - 1e-9))
            feas5 = float(np.isfinite(gk[rule].values).mean())
            rows.append(dict(m=m, rho=rho, tgt_rank=tr, rule=rule, ratio_med=med, ratio_lo=lo, ratio_hi=hi,
                             share_cheaper_than_mean=share, feas5=feas5, n=len(g)))
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(OUT, "synthetic_ratio_summary.csv"), index=False)
    return R


def fig_synthetic(Y, fname="fig_synthetic"):
    R = synthetic_ratios()
    if R is None:
        return
    rhos = [0.0, 0.5, 0.9]
    fig, axes = plt.subplots(2, len(rhos), figsize=(7.0, 3.6), sharex=True)
    for c, rho in enumerate(rhos):
        for rule in MAIN:
            q = R[(R.rho == rho) & (R.rule == rule) & (R.tgt_rank == 2)].sort_values("m")
            axes[0, c].plot(q.m, q.ratio_med, color=COLOR[rule], ls=LS[rule], marker=MK[rule], ms=3, lw=1.1, label=RULE_NAME[rule])
            axes[0, c].fill_between(q.m, q.ratio_lo, q.ratio_hi, color=COLOR[rule], alpha=0.10, lw=0)
            axes[1, c].plot(q.m, q.feas5, color=COLOR[rule], ls=LS[rule], marker=MK[rule], ms=3, lw=1.1)
        axes[0, c].set_yscale("log"); axes[0, c].set_xscale("log")
        axes[0, c].axhline(1.0, color="#52514e", lw=0.5)
        axes[0, c].set_title(f"task correlation $\\rho={rho}$", fontsize=7.5)
        axes[1, c].set_xlabel("number of tasks $m$")
        axes[1, c].set_ylim(-0.03, 1.03)
        axes[0, c].grid(True, axis="y"); axes[1, c].grid(True, axis="y")
        for a_ in (axes[0, c], axes[1, c]):
            plain_log_ticks(a_, [5, 11, 23, 47])
        plain_log_ticks(axes[0, c], None, [0.05, 0.1, 0.2, 0.5, 1, 2])
    axes[0, 0].set_ylabel("$C^*_A / C^*_{\\rm mean}$ (median)")
    axes[1, 0].set_ylabel("share reaching first\nplace with $g=5$")
    axes[0, 0].legend(fontsize=5.6, ncol=1, loc="lower left", handlelength=2.0)
    fig.tight_layout(w_pad=0.6, h_pad=0.6)
    savefig(fig, fname)


SYN = synthetic_analysis()
fig_synthetic(SYN)


# =========================================================================================
# 5. robustness to cap and to the gain-response model (HELM)
# =========================================================================================
def helm_variants():
    out = {}
    for tag, f in [("colmax", "helm_colmax.csv"), ("prop", "helm_prop.csv"), ("logit", "helm_logit.csv")]:
        if os.path.exists(os.path.join(RES, f)):
            df, meta = load(f)
            df["m"] = 57
            df["board"] = "helm"
            checks[f] = check_integrity(df, meta, f)
            out[tag] = df
    return out


HV = helm_variants()


def bucket_of(rank, b="helm"):
    for lo, hi in BUCKETS[b]:
        if lo <= rank <= hi:
            return bucket_label(lo, hi, 79)
    return ""


def tab_colmax(fname="tab_colmax_helm"):
    if "colmax" not in HV or "helm" not in D:
        return
    A = D["helm"]; Cm = HV["colmax"]
    key = ["target", "rule", "measure", "param"]
    a = A[A.measure == "cost"][["target", "rule", "native_rank", "value"]].rename(columns={"value": "v_cap100"})
    c = Cm[Cm.measure == "cost"][["target", "rule", "value"]].rename(columns={"value": "v_colmax"})
    j = a.merge(c, on=["target", "rule"])
    j["bucket"] = j.native_rank.map(bucket_of)
    j = j[j.bucket.isin(LABS["helm"][:3])]
    rows = []
    for rule in RULES_TAB:
        if rule == "q25":
            continue
        cells = [RULE_NAME[rule]]
        for bk in LABS["helm"][:3]:
            q = j[(j.rule == rule) & (j.bucket == bk)]
            fe = np.isfinite(q.v_colmax)
            ratio = (q.v_colmax / q.v_cap100.where(q.v_cap100 > 0))[fe & (q.v_cap100 > 0)]
            cells += [f"{fe.mean():.2f}", fmt(float(np.median(ratio))) if len(ratio) else "--"]
        rows.append(cells)
    head = ["rule"] + [x for bk in LABS["helm"][:3] for x in (f"{bk}: feas.", "ratio")]
    lines = [r"\begin{tabular}{l" + "rr" * 3 + "}", r"\toprule",
             " & ".join([""] + [f"\\multicolumn{{2}}{{c}}{{ranks {bk}}}" for bk in LABS["helm"][:3]]) + r" \\",
             " & ".join(["rule"] + ["feasible", "cost ratio"] * 3) + r" \\", r"\midrule"]
    for r in rows:
        lines.append(" & ".join(r) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, fname + ".tex"), "w").write("\n".join(lines))
    j.to_csv(os.path.join(OUT, "colmax_vs_cap100.csv"), index=False)


def tab_response(fname="tab_response_helm"):
    """median breadth (share feasible) per rule for the proportional and logit response models, buckets 2-5/6-15."""
    if "prop" not in HV or "logit" not in HV:
        return
    spec = [("prop", 0.25, r"$\rho=0.25$"), ("prop", 0.5, r"$\rho=0.5$"), ("logit", 1.0, r"$\tau=1$"), ("logit", 2.0, r"$\tau=2$")]
    bks = LABS["helm"][:2]
    lines = [r"\begin{tabular}{l" + "r" * (len(spec) * len(bks)) + "}", r"\toprule",
             " & ".join([""] + [f"\\multicolumn{{{len(bks)}}}{{c}}{{{lab}}}" for _, _, lab in spec]) + r" \\",
             " & ".join(["rule"] + [bk for _ in spec for bk in bks]) + r" \\", r"\midrule"]
    for rule in RULES_TAB:
        if rule in ("q25", "max"):
            continue
        cells = [RULE_NAME[rule]]
        for tag, p, _ in spec:
            df = HV[tag]
            for bk in bks:
                q = df[(df.rule == rule) & (df.measure == "count") & (np.isclose(df.pnum, p))]
                q = q[q.native_rank.map(bucket_of) == bk]
                v = q.value.values
                med = np.median(np.where(np.isfinite(v), v, np.inf))
                cells.append(f"{fmtk(med)} ({np.isfinite(v).mean():.2f})")
                pn_ = {("prop", 0.25): "PropQuarter", ("prop", 0.5): "PropHalf", ("logit", 1.0): "LogitOne", ("logit", 2.0): "LogitTwo"}[(tag, p)]
                mac(f"Rsp{pn_}{RN[rule]}{BKL[LABS['helm'].index(bk)]}", fmtk(med)); mac(f"RspFeas{pn_}{RN[rule]}{BKL[LABS['helm'].index(bk)]}", pct(np.isfinite(v).mean()))
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, fname + ".tex"), "w").write("\n".join(lines))


tab_colmax()
tab_response()


# =========================================================================================
# 6. pairwise comparisons, rank correlation with the native gap
# =========================================================================================
def pairwise_share(b, rules=MAIN, measure="cost", with_ci=True):
    df = D[b]
    ct = common_targets(df, b)
    d = df[(df.measure == measure) & df.target.isin(ct) & df.rule.isin(rules)]
    P = d.pivot(index="target", columns="rule", values="value")
    P = P.dropna()
    res = pd.DataFrame(index=rules, columns=rules, dtype=float)
    ci = {}
    rng = np.random.default_rng(5)
    for a in rules:
        for c in rules:
            if a == c:
                continue
            x = P[a].values; y = P[c].values
            # a is cheaper than c; ties (both ~0, or equal) count 1/2
            w = (x < y - 1e-9).astype(float) + 0.5 * (np.abs(x - y) <= 1e-9)
            res.loc[a, c] = w.mean()
            if with_ci:
                bs = [w[rng.integers(0, len(w), len(w))].mean() for _ in range(1000)]
                ci[(a, c)] = (np.quantile(bs, 0.025), np.quantile(bs, 0.975))
    return res, ci, len(P)


def tab_pairwise(b, fname, rules=MAIN):
    if b not in D:
        return
    res, ci, n = pairwise_share(b, rules)
    lines = [r"\begin{tabular}{l" + "r" * len(rules) + "}", r"\toprule",
             " & ".join(["cheaper $\\downarrow$ than $\\rightarrow$"] + [RULE_NAME[r] for r in rules]) + r" \\", r"\midrule"]
    for a in rules:
        cells = []
        for c in rules:
            cells.append("--" if a == c else f"{res.loc[a, c]:.2f}")
        lines.append(RULE_NAME[a] + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, fname + ".tex"), "w").write("\n".join(lines))
    res.to_csv(os.path.join(OUT, fname + ".csv"))
    pd.DataFrame([dict(a=a, c=c, lo=v[0], hi=v[1]) for (a, c), v in ci.items()]).to_csv(os.path.join(OUT, fname + "_ci.csv"), index=False)
    mac(f"PairN{BN[b]}", n)
    return res, ci, n


def spearman_native(b):
    """rank correlation between the mean-gap (C*_mean/m, the native-gap proxy) and C*_A/m over targets with positive gaps"""
    df = D[b]
    ct = common_targets(df, b)
    d = df[(df.measure == "cost") & df.target.isin(ct)]
    P = d.pivot(index="target", columns="rule", values="value").dropna()
    P = P[P["mean"] > 1e-3]
    out = []
    for r in RULES_TAB:
        if r == "mean":
            continue
        rho, p = stats.spearmanr(P["mean"], P[r])
        rng = np.random.default_rng(9)
        bs = []
        for _ in range(500):
            i = rng.integers(0, len(P), len(P))
            bs.append(stats.spearmanr(P["mean"].values[i], P[r].values[i])[0])
        out.append(dict(board=b, rule=r, rho=rho, lo=np.nanquantile(bs, .025), hi=np.nanquantile(bs, .975), n=len(P)))
    return pd.DataFrame(out)


SPR = pd.concat([spearman_native(b) for b in D]) if D else None
if SPR is not None:
    SPR.to_csv(os.path.join(OUT, "spearman_native_gap.csv"), index=False)
for b in D:
    tab_pairwise(b, f"tab_pairwise_{b}")


def fig_rank_dependence(fname="fig_rank_cost"):
    panels = [b for b in ("helm", "oll6", "oll37") if b in D]
    fig, axes = plt.subplots(1, len(panels), figsize=(2.4 * len(panels) + 0.3, 2.5), sharey=False)
    axes = np.atleast_1d(axes)
    for ax, b in zip(axes, panels):
        df = D[b]; m = df.m.iloc[0]
        d = df[(df.measure == "cost") & (df.native_rank >= 2)]
        for rule in MAIN:
            q = d[d.rule == rule]
            if q.native_rank.nunique() > 200:      # dense: median in log-spaced rank bins
                edges = np.unique(np.round(np.geomspace(2, q.native_rank.max() + 1, 14)).astype(int))
                xs, ys = [], []
                for lo, hi in zip(edges[:-1], edges[1:]):
                    z = q[(q.native_rank >= lo) & (q.native_rank < hi)]
                    if len(z):
                        xs.append(np.exp(np.mean(np.log(z.native_rank)))); ys.append(np.median(z.value) / m)
                ax.plot(xs, ys, color=COLOR[rule], ls=LS[rule], lw=1.1, label=RULE_NAME[rule])
            else:
                z = q.groupby("native_rank").value.median().sort_index()
                if b == "helm":           # 78 targets: median within windows of ranks
                    z = z.rolling(5, center=True, min_periods=2).median()
                ax.plot(z.index, z.values / m, color=COLOR[rule], ls=LS[rule], marker=MK[rule] if b != "helm" else None,
                        ms=2.5, lw=1.1, label=RULE_NAME[rule])
        ax.set_xscale("log"); ax.set_yscale("log")
        plain_log_ticks(ax, [2, 5, 10, 20, 50] if b == "helm" else [2, 5, 10, 100, 1000])
        ax.set_ylim(bottom=5e-3)
        ax.set_title(BOARDS[b][1].split(" (")[0] + f" ($m={m}$)", fontsize=7.5)
        ax.set_xlabel("native rank of the target")
        ax.grid(True, axis="y")
    axes[0].set_ylabel("total gain per task, $C^*/m$ (points)")
    axes[0].legend(fontsize=5.8, loc="upper left", handlelength=2.0)
    fig.tight_layout(w_pad=0.5)
    savefig(fig, fname)


fig_rank_dependence()


# =========================================================================================
# 7. leaderboard-composition / score-noise robustness
# =========================================================================================
ROB = {}
for tag in ["helm_subsample", "helm_noise", "oll6off_subsample"]:
    f = f"robust_{tag}.csv"
    if os.path.exists(os.path.join(RES, f)):
        df, meta = load(f)
        df["param"] = df["param"].fillna("")
        key = ["draw", "full_rank", "rule", "measure", "gain", "param"]
        assert not df.duplicated(key).any() and df.verified.all(), f
        exp = df.draw.nunique() * df.full_rank.nunique()
        assert df.groupby(["rule", "measure", "param"]).size().eq(exp).all(), "incomplete robustness grid " + f
        ROB[tag] = df


def robust_tables():
    """For every target rank / rule: median and 90% range across draws of C*/m and of k*(inf);
    plus share of draws in which each rule pair keeps its base-board order."""
    out = []
    for tag, df in ROB.items():
        b = "helm" if tag.startswith("helm") else "oll6off"
        base = D[b]
        m_full = base.m.iloc[0]
        m_draw = None
        for (fr, rule, meas, pn), g in df.groupby(["full_rank", "rule", "measure", "pnum"], dropna=False):
            if meas == "count" and not np.isinf(pn):
                continue
            if meas == "cost2":
                continue
            v = g.value.values
            x = v / g.m_draw.values if meas == "cost" else v
            b0 = base[(base.native_rank == fr) & (base.rule == rule) & (base.measure == meas) & (base.pnum.fillna(-1) == (pn if not np.isnan(pn) else -1))]
            base_v = float(b0.value.iloc[0]) / (m_full if meas == "cost" else 1.0) if len(b0) else np.nan
            fin = np.isfinite(x)
            out.append(dict(tag=tag, full_rank=fr, rule=rule, measure=meas, base=base_v, med=float(np.median(x[fin])) if fin.any() else np.nan,
                            q05=float(np.quantile(x[fin], .05)) if fin.any() else np.nan, q95=float(np.quantile(x[fin], .95)) if fin.any() else np.nan,
                            feas=float(fin.mean()), n_draws=len(x)))
    R = pd.DataFrame(out)
    if len(R):
        R.to_csv(os.path.join(OUT, "robust_summary.csv"), index=False)
    return R


RB = robust_tables()


def robust_order_shares():
    """share of (draw, target) pairs in which rule A is cheaper (cost) than rule B, vs. the same share on the full board"""
    pairs = [("median", "mean"), ("min", "mean"), ("plurality", "mean"), ("borda", "mean"), ("copeland", "mean"), ("plurality", "median"), ("borda", "median")]
    rows = []
    for tag, df in ROB.items():
        b = "helm" if tag.startswith("helm") else "oll6off"
        base = D[b]
        d = df[df.measure == "cost"].pivot_table(index=["draw", "full_rank"], columns="rule", values="value", aggfunc="first")
        bd = base[(base.measure == "cost") & (base.native_rank.isin(d.reset_index().full_rank.unique()))].pivot_table(index="native_rank", columns="rule", values="value", aggfunc="first")
        for a, c in pairs:
            w = (d[a] < d[c] - 1e-9).astype(float).values
            wb = (bd[a] < bd[c] - 1e-9).astype(float).values
            # cluster over targets: average within full_rank first
            per_t = pd.Series(w, index=d.index.get_level_values("full_rank")).groupby(level=0).mean()
            rows.append(dict(tag=tag, a=a, c=c, share_draws=float(w.mean()), share_base=float(wb.mean()), n=len(w),
                             min_over_targets=float(per_t.min()), max_over_targets=float(per_t.max())))
    R = pd.DataFrame(rows)
    if len(R):
        R.to_csv(os.path.join(OUT, "robust_order_shares.csv"), index=False)
    return R


ROS = robust_order_shares()


# =========================================================================================
# 8. descriptive calibration of g: observed fine-tuning gains on OLL
# =========================================================================================
def finetune_calibration():
    f = os.path.join(ROOT, "data", "oll_finetune_gains.csv")
    if not os.path.exists(f):
        return None
    P = pd.read_csv(f)
    cols = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
    rows = []
    for c in cols:
        x = P[c].values
        rows.append(dict(benchmark=c, n=len(x), p50=np.median(x), p90=np.quantile(x, .9), p99=np.quantile(x, .99), max=x.max(),
                         **{f"share_ge_{g}": float(np.mean(x >= g)) for g in (2, 5, 10, 20)}))
    allx = P[cols].values.ravel()
    rows.append(dict(benchmark="all pairs x benchmarks", n=len(allx), p50=np.median(allx), p90=np.quantile(allx, .9),
                     p99=np.quantile(allx, .99), max=allx.max(), **{f"share_ge_{g}": float(np.mean(allx >= g)) for g in (2, 5, 10, 20)}))
    C = pd.DataFrame(rows)
    C.to_csv(os.path.join(OUT, "finetune_gain_calibration.csv"), index=False)
    lines = [r"\begin{tabular}{lrrrrrrrr}", r"\toprule",
             r"benchmark & pairs & median & p90 & p99 & max & $\ge2$ & $\ge5$ & $\ge10$ \\", r"\midrule"]
    for _, r in C.iterrows():
        lines.append(f"{r.benchmark} & {int(r.n)} & {r.p50:.2f} & {r.p90:.1f} & {r.p99:.1f} & {r['max']:.1f} & {r.share_ge_2:.2f} & {r.share_ge_5:.2f} & {r.share_ge_10:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, "tab_finetune_gain.tex"), "w").write("\n".join(lines))
    mac("FtPairs", len(P))
    a = C.iloc[-1]
    for g in (2, 5, 10, 20):
        mac(f"FtShare{ {2:'Two',5:'Five',10:'Ten',20:'Twenty'}[g] }", pct(a[f'share_ge_{g}']))
    mac("FtPninety", f"{a.p90:.1f}"); mac("FtPninetynine", f"{a.p99:.1f}")
    return C


FT = finetune_calibration()
print(FT)


# =========================================================================================
# 8b. targeting vs across-the-board improvement
# =========================================================================================
UNI = {}
for _b in D:
    f = f"uniform_{_b}.csv"
    if os.path.exists(os.path.join(RES, f)):
        u = pd.read_csv(os.path.join(RES, f))
        assert not u.duplicated(["target", "rule"]).any()
        UNI[_b] = u


def targeting_tables():
    for b, u in UNI.items():
        df = D[b]
        ct = common_targets(df, b)
        c = df[(df.measure == "cost") & df.target.isin(ct)][["target", "rule", "native_rank", "value"]]
        j = c.merge(u[["target", "rule", "d_uniform", "cost_uniform"]], on=["target", "rule"], how="inner")
        j = j[j.value > 1e-3]
        j["ratio"] = j.cost_uniform / j.value
        assert (j.ratio[np.isfinite(j.ratio)] >= 1 - 1e-4).all(), "uniform improvement cannot beat the optimum"
        j, labs = bucketize(j.rename(columns={}), b)
        rows = []
        for (rule, bk), g in j.groupby(["rule", "bucket"]):
            if bk == "":
                continue
            r = g.ratio.values
            fin = np.isfinite(r)
            med, lo, hi = boot_ci(np.where(fin, r, np.inf), seed=6)
            rows.append(dict(board=b, rule=rule, bucket=bk, n=len(r), med=med, lo=lo, hi=hi, feas=float(fin.mean()),
                             d_med=float(np.median(g.d_uniform[np.isfinite(g.d_uniform)])) if np.isfinite(g.d_uniform).any() else np.nan))
        T = pd.DataFrame(rows)
        T.to_csv(os.path.join(OUT, f"targeting_advantage_{b}.csv"), index=False)
        bks = [x for x in LABS[b] if x in set(T.bucket)]
        lines = [r"\begin{tabular}{l" + "r" * len(bks) + "}", r"\toprule", " & ".join(["rule"] + bks) + r" \\", r"\midrule"]
        for r in RULES_TAB:
            if r in ("q25", "max"):
                continue
            cells = []
            for bk in bks:
                q = T[(T.rule == r) & (T.bucket == bk)]
                cells.append(fmt(float(q.med.iloc[0])) if len(q) else "--")
            lines.append(RULE_NAME[r] + " & " + " & ".join(cells) + r" \\")
        lines += [r"\bottomrule", r"\end{tabular}"]
        open(os.path.join(TAB, f"tab_targeting_{b}.tex"), "w").write("\n".join(lines))
        for _, r in T.iterrows():
            mac(f"TA{BN[b]}{RN[r.rule]}{BKL[LABS[b].index(r.bucket)]}", fmt(r.med))


targeting_tables()


# =========================================================================================
# 8c. case study: two HELM targets
# =========================================================================================
def case_study(b="helm", ranks=(2, 10)):
    if b not in D:
        return
    df = D[b]
    lines = [r"\begin{tabular}{l" + "rrrrr" * len(ranks) + "}", r"\toprule"]
    names = {}
    for r in ranks:
        names[r] = df[df.native_rank == r].target.iloc[0]
    lines.append(" & ".join([""] + [f"\\multicolumn{{5}}{{c}}{{native rank {r}: {tex_escape(short_name(names[r], 30))}}}" for r in ranks]) + r" \\")
    lines.append(" & ".join(["rule"] + ["$C^*$", "plan $k$", "$k^*(\\infty)$", "$k^*(10)$", "$k^*(5)$"] * len(ranks)) + r" \\")
    lines.append(r"\midrule")
    for rule in RULES_TAB:
        if rule in ("q25", "max"):
            continue
        cells = [RULE_NAME[rule]]
        for r in ranks:
            q = df[(df.native_rank == r) & (df.rule == rule)]
            c = q[q.measure == "cost"].iloc[0]
            ks = {p: q[(q.measure == "count") & (q.pnum == p)].value.iloc[0] for p in (np.inf, 10.0, 5.0)}
            cells += [fmt(c.value), str(int(c.plan_k)), fmtk(ks[np.inf]), fmtk(ks[10.0]), fmtk(ks[5.0])]
            mac(f"CaseC{BN[b]}{RN[rule]}R{ {2:'Two',10:'Ten'}.get(r, str(r)) }", fmt(c.value))
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, f"tab_case_{b}.tex"), "w").write("\n".join(lines))
    for r in ranks:
        mac(f"CaseName{BN[b]}R{ {2:'Two',10:'Ten'}.get(r, str(r)) }", tex_escape(names[r]))


case_study()


# =========================================================================================
# 8d. appendix tables: spearman, robustness
# =========================================================================================
def tab_spearman():
    if SPR is None:
        return
    boards = [b for b in ("helm", "oll6", "oll6off") if b in set(SPR.board)]
    lines = [r"\begin{tabular}{l" + "r" * len(boards) + "}", r"\toprule",
             " & ".join(["rule"] + [f"{BOARDS[b][1].split(' (')[0]}{' (official)' if b == 'oll6off' else ''} ($n={int(SPR[SPR.board == b].n.iloc[0])}$)" for b in boards]) + r" \\", r"\midrule"]
    for rule in RULES_TAB:
        if rule == "mean":
            continue
        cells = []
        for b in boards:
            q = SPR[(SPR.board == b) & (SPR.rule == rule)].iloc[0]
            cells.append(f"{q.rho:.2f} [{q.lo:.2f}, {q.hi:.2f}]")
        lines.append(RULE_NAME[rule] + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, "tab_spearman.tex"), "w").write("\n".join(lines))


tab_spearman()


def tab_robust(tagnames=(("helm_subsample", "HELM, 80\\% rivals and tasks"), ("helm_noise", "HELM, binomial score noise"),
                         ("oll6off_subsample", "OLL-6 official, 80\\% rivals and tasks")), ranks=(5, 10)):
    if len(RB) == 0:
        return
    lines = [r"\begin{tabular}{llrrrrr}", r"\toprule", r"perturbation & rule & \multicolumn{3}{c}{target rank " + str(ranks[0]) + r"} & \multicolumn{2}{c}{rank " + str(ranks[1]) + r"} \\",
             r" & & full board & draws: median & [5\%, 95\%] & full board & draws: median \\", r"\midrule"]
    for tag, lab in tagnames:
        if tag not in set(RB.tag):
            continue
        for i, rule in enumerate(MAIN):
            cells = []
            for k, r in enumerate(ranks):
                q = RB[(RB.tag == tag) & (RB.rule == rule) & (RB.measure == "cost") & (RB.full_rank == r)]
                if not len(q):
                    cells += ["--"] * (3 if k == 0 else 2)
                    continue
                q = q.iloc[0]
                cells += [fmt(q.base), fmt(q.med)] + ([f"[{fmt(q.q05)}, {fmt(q.q95)}]"] if k == 0 else [])
            lines.append((lab if i == 0 else "") + " & " + RULE_NAME[rule] + " & " + " & ".join(cells) + r" \\")
        lines.append(r"\midrule")
    lines[-1] = r"\bottomrule"
    lines.append(r"\end{tabular}")
    open(os.path.join(TAB, "tab_robust.tex"), "w").write("\n".join(lines))


tab_robust()


# =========================================================================================
# 9. numbers.tex  (every number quoted in the text comes from here)
# =========================================================================================


def summary_macros():
    for b, S_ in SUMM.items():
        for _, r in S_.iterrows():
            bi = BKL[LABS[b].index(r.bucket)]
            base = f"{BN[b]}{RN[r.rule]}{bi}"
            if r.measure in ("cost", "cost2"):
                nm = "Cost" if r.measure == "cost" else "Costtwo"
                mac(f"{nm}{base}", fmt(r.med)); mac(f"{nm}Lo{base}", fmt(r.lo)); mac(f"{nm}Hi{base}", fmt(r.hi))
                mac(f"Nt{BN[b]}{bi}", int(r.n))
            else:
                if r.param in GN:
                    g = GN[r.param]
                    mac(f"K{g}{base}", fmtk(r.med)); mac(f"Feas{g}{base}", pct(r.feas))
                    mac(f"Kf{g}{base}", fmtk(r.med_feasible) if np.isfinite(r.med_feasible) else "--")


def ratio_macros():
    for b, S_ in SUMM.items():
        for bi, bk in zip(BKL, LABS[b]):
            for rule in ("median", "min", "plurality", "borda", "copeland", "zmean"):
                a = get(b, "mean", "cost", bk); c = get(b, rule, "cost", bk)
                if np.isfinite(a) and np.isfinite(c) and c > 0:
                    mac(f"RatioMeanOver{RN[rule]}{BN[b]}{bi}", fmt(a / c))


def board_macros():
    for b in D:
        B, native, files = board_obj(b)
        mac(f"N{BN[b]}", B.n); mac(f"M{BN[b]}", B.m)
        mac(f"Nall{BN[b]}", D[b].target.nunique())
        mac(f"Ncommon{BN[b]}", len(common_targets(D[b], b)))
        for bi, bk in zip(BKL, LABS[b]):
            mac(f"Bk{BN[b]}{bi}", bk.replace("--", "--"))


def extra_macros():
    # spearman
    if SPR is not None:
        for b in SPR.board.unique():
            q = SPR[SPR.board == b]
            for _, r in q.iterrows():
                mac(f"Spr{BN[b]}{RN[r.rule]}", f"{r.rho:.2f}")
            mac(f"Spr{BN[b]}Min", f"{q.rho.min():.2f}"); mac(f"Spr{BN[b]}Max", f"{q.rho.max():.2f}")
            mac(f"Spr{BN[b]}N", int(q.n.iloc[0]))
    # pairwise shares (main rules)
    for b in D:
        res, ci, n = pairwise_share(b, MAIN, with_ci=False)
        mac(f"PwN{BN[b]}", n)
        for a in MAIN:
            for c in MAIN:
                if a != c:
                    mac(f"Pw{BN[b]}{RN[a]}Cheaper{RN[c]}", pct(res.loc[a, c]))
    # robustness order shares
    if len(ROS):
        tn = {"helm_subsample": "HelmSub", "helm_noise": "HelmNoise", "oll6off_subsample": "OllSub"}
        for _, r in ROS.iterrows():
            mac(f"Rob{tn[r.tag]}{RN[r.a]}Cheaper{RN[r.c]}", pct(r.share_draws))
            mac(f"RobBase{tn[r.tag]}{RN[r.a]}Cheaper{RN[r.c]}", pct(r.share_base))
            mac(f"RobMin{tn[r.tag]}{RN[r.a]}Cheaper{RN[r.c]}", pct(r.min_over_targets))
        for tag, name in tn.items():
            mac(f"RobDraws{name}", int(ROB[tag].draw.nunique()))
    # colmax ratios
    f = os.path.join(OUT, "colmax_vs_cap100.csv")
    if os.path.exists(f):
        j = pd.read_csv(f)
        for rule in RULES_TAB:
            for bi, bk in zip(BKL, LABS["helm"][:3]):
                q = j[(j.rule == rule) & (j.bucket == bk)]
                if len(q):
                    fe = np.isfinite(q.v_colmax)
                    mac(f"ColFeas{RN[rule]}{bi}", pct(fe.mean()))
                    rr = (q.v_colmax / q.v_cap100.where(q.v_cap100 > 0))[fe & (q.v_cap100 > 0)]
                    if len(rr):
                        mac(f"ColRatio{RN[rule]}{bi}", fmt(float(np.median(rr))))
    # frontier crossing: smallest g in the grid at which the mean needs no more tasks than the median
    for name in ("helm", "oll6off"):
        f = os.path.join(RES, f"frontier_{name}.csv")
        if os.path.exists(f):
            F = pd.read_csv(f)
            for r in sorted(F.native_rank.unique()):
                q = F[F.native_rank == r]
                km = q[q.rule == "mean"].set_index("g").k; kd = q[q.rule == "median"].set_index("g").k
                gs = [g for g in sorted(km.index) if np.isfinite(km[g]) and km[g] <= kd[g]]
                mac(f"FrCross{BN[name]}R{ {2:'Two',5:'Five',10:'Ten',20:'Twenty'}[int(r)] }", f"{gs[0]:g}" if gs else "none")
                g_first = lambda rule: (lambda z: f"{z.g[np.isfinite(z.k)].min():g}" if np.isfinite(z.k).any() else "none")(q[q.rule == rule].sort_values("g"))
                for rule in ("mean", "median"):
                    mac(f"FrFirst{BN[name]}{RN[rule]}R{ {2:'Two',5:'Five',10:'Ten',20:'Twenty'}[int(r)] }", g_first(rule))
    # solver statuses
    tot = {"rows": 0, "timelimit": 0, "thinned": 0, "infeasible": 0, "nosol": 0}
    gaps = []
    for b, df in D.items():
        tot["rows"] += len(df)
        tot["timelimit"] += int((df.status == "timelimit").sum()); tot["thinned"] += int((df.status == "thinned_ub").sum())
        tot["infeasible"] += int((df.status == "infeasible").sum()); tot["nosol"] += int(df.status.str.startswith("nosol").sum())
        gaps.append(df[df.status == "optimal"].gap.max())
        mac(f"Stat{BN[b]}Rows", len(df))
        mac(f"Stat{BN[b]}Thin", int((df.status == "thinned_ub").sum()))
        mac(f"Stat{BN[b]}Tlim", int((df.status == "timelimit").sum()))
    for k, v in tot.items():
        mac(f"StatAll{k.capitalize()}", v)
    mac("StatMaxGap", f"{np.nanmax(gaps):.1e}")
    # synthetic
    R = pd.read_csv(os.path.join(OUT, "synthetic_ratio_summary.csv")) if os.path.exists(os.path.join(OUT, "synthetic_ratio_summary.csv")) else None
    if R is not None:
        MN = {5: "Five", 11: "Eleven", 23: "TwentyThree", 47: "FortySeven"}; RHN = {0.0: "Zero", 0.5: "Half", 0.9: "Nine"}
        for _, r in R[(R.tgt_rank == 2) & R.rho.isin(RHN)].iterrows():
            mac(f"SynRatio{RN[r.rule]}M{MN[int(r.m)]}Rho{RHN[r.rho]}", fmt(r.ratio_med))
            mac(f"SynFeas{RN[r.rule]}M{MN[int(r.m)]}Rho{RHN[r.rho]}", pct(r.feas5))
            mac(f"SynCheap{RN[r.rule]}M{MN[int(r.m)]}Rho{RHN[r.rho]}", pct(r.share_cheaper_than_mean))
        mac("SynReps", int(R.n.iloc[0]))


def write_numbers():
    summary_macros(); ratio_macros(); board_macros(); extra_macros()
    if os.path.exists(os.path.join(RES, "test_known_answers.json")):
        t = json.load(open(os.path.join(RES, "test_known_answers.json")))
        mac("TestCard", t["cardinal_checks"]); mac("TestOS", t["orderstat_exact_checks"])
        mac("TestEven", t["even_median_checks"]); mac("TestOrd", t["ordinal_checks"])
    lines = ["% generated by code/analyse.py -- do not edit"]
    for k, v in sorted(NUM.items()):
        assert k.isalpha(), k
        lines.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    open(os.path.join(ROOT, "paper", "numbers.tex"), "w").write("\n".join(lines) + "\n")
    print("numbers.tex:", len(NUM), "macros")


write_numbers()
