"""Fig. 3 (headline): how the breadth of first place changes with the number of tasks m, same models, rule against mean.
y = geometric mean over random task subsets (and targets of rank 2, 3, 5, 8) of the ratio k*_rule / k*_mean of the breadth fractions;
band = 95% bootstrap over subsets (500 draws, subsets resampled within each m); open marker = the full board (one subset, 4 targets, no band).
Rows: HELM (random subsets of the 57 subjects), OLLB sub-tasks (random subsets of the 39 sub-tasks).
Columns: per-task budget B in standard deviations of the task over the board (0.5, 1, 2). Source: e2_helm57.csv, e2_ollfine_clean.csv.
Pairs with a zero breadth in either rule are dropped, as in the pre-registered slope test (R4)."""
import warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore", category=RuntimeWarning)  # log of the masked zero-breadth pairs; they are dropped by `ok`
from figcommon import *

A = args(__doc__)
RUL = ["median", "q75", "copeland", "plurality", "borda", "min"]
SIGS = [0.5, 1.0, 2.0]
FILES = [("helm57", "e2_helm57.csv", "HELM MMLU"), ("ollfine", "e2_ollfine_clean.csv", "OLLB sub-tasks")]

def ratios(E, sig, rt):
    Er = E[(E.kind.isin(["random", "free_all"])) & (E.sig == sig)]
    rows = []
    for m_, g in Er.groupby("m"):
        P = g.pivot_table(index=["rep", "rank"], columns="rule", values="frac", aggfunc="first")
        if rt not in P or "mean" not in P: continue
        ok = P[rt].notna() & P["mean"].notna() & (P["mean"] > 0) & (P[rt] > 0)
        rows.append(pd.DataFrame({"m": m_, "rep": P.index.get_level_values("rep"), "lr": np.log(P[rt] / P["mean"]).where(ok).values}))
    return pd.concat(rows).dropna()

def boot(d, nb=500):
    rng = np.random.default_rng(RNG_SEED)
    groups = [g.lr.values for _, g in d.groupby("rep")]
    if len(groups) < 10: return d.lr.mean(), np.nan, np.nan
    mus = [np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]).mean() for _ in range(nb)]
    return d.lr.mean(), *np.quantile(mus, [.025, .975])

def main():
    fig, axs = plt.subplots(2, 3, figsize=(FULL, 3.9), sharex="row", sharey=True, constrained_layout=True)
    for r_, (b, f, nm) in enumerate(FILES):
        E = pd.read_csv(pathlib.Path(A.results) / f)
        for c, sig in enumerate(SIGS):
            ax = axs[r_, c]
            for rt in RUL:
                D = ratios(E, sig, rt); xs, ms, los, his = [], [], [], []
                for m_, d in D.groupby("m"):
                    mu, lo, hi = boot(d); xs.append(m_); ms.append(mu); los.append(lo); his.append(hi)
                xs, ms, los, his = map(np.array, (xs, ms, los, his))
                s = STYLE[rt]; band = ~np.isnan(los)
                ax.plot(xs[band], np.exp(ms[band]), color=s["color"], marker=s["marker"], ls=s["ls"], label=s["label"])
                ax.fill_between(xs[band], np.exp(los[band]), np.exp(his[band]), color=s["color"], alpha=0.12, lw=0)
                if (~band).any():   # full board: no band, open marker, joined by a dotted segment to the last subset size
                    ax.plot(xs[~band], np.exp(ms[~band]), color=s["color"], marker=s["marker"], mfc="white", ls="none")
                    ax.plot([xs[band][-1], xs[~band][0]], [np.exp(ms[band][-1]), np.exp(ms[~band][0])], color=s["color"], lw=0.6, ls=":")
            ax.axhline(1, color="k", lw=0.6)
            ax.set_xscale("log"); ax.set_yscale("log"); ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
            ax.set_ylim(0.05, 9); ax.set_yticks([0.125, 0.25, 0.5, 1, 2, 4, 8]); ax.set_yticklabels(["⅛", "¼", "½", "1", "2", "4", "8"]); ax.yaxis.set_minor_formatter(mpl.ticker.NullFormatter())
            mm = sorted(E[E.kind.isin(["random", "free_all"])].m.unique())
            ax.set_xticks(mm); ax.set_xticklabels([str(x) for x in mm])
            ax.set_title(f"{nm}, B = {sig:g} sd" if True else "", fontsize=FS_LABEL)
            if r_ == 1: ax.set_xlabel("number of tasks m")
    for r_ in range(2): axs[r_, 0].set_ylabel("breadth ratio  k*(rule) / k*(mean)")
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=6, handlelength=2.4, columnspacing=1.0)
    save(fig, A.out, "fig_m_effect")

if __name__ == "__main__":
    main()
