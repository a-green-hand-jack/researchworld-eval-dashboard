"""Fig. 1: held-out RMSE (training-sd units) on the benchmarks not run, against the number k run, one panel per suite.
Predictor = factor-analysis posterior mean for every selector. Also writes results/tables/curves.csv (all k, all selectors,
with 95% family-cluster-bootstrap CIs). Panel titles: N = benchmarks in the suite, n = held-out test models."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
TAG = sys.argv[1] if len(sys.argv) > 1 else "main"; PROTO = sys.argv[2] if len(sys.argv) > 2 else "family"
SEL = ["random", "strat", "medoid", "fa_opt", "emp", "oracle"]
rows = []
NB = {s: pd.read_csv(os.path.join(ROOT, 'data', 'suites', f'{s}.csv'), nrows=1, index_col=0).shape[1] for s in SUITES}
fig, axes = plt.subplots(3, 3, figsize=(5.5, 5.0), sharey=False)
for ax, s in zip(axes.ravel(), SUITES):
    d = load(s, PROTO, TAG)
    if d is None:
        ax.set_visible(False); continue
    models, fams = suite_models(d); B = Boot(models, fams, B=1000)
    ks = sorted(k for k in d.k.unique() if k < 100)
    for sel in ["none"] + [x for x in STYLE if x not in ("none",)]:
        pred = "mean" if sel == "none" else "fa"
        for k in ks:
            v = per_model(d, sel, pred, k).reindex(models).values
            if np.isnan(v).all(): continue
            ok = ~np.isnan(v)
            if sel != "none" and sel != "oracle" and False: pass
            p, lo, hi = B.ci(v, tf=np.sqrt)
            rows.append(dict(suite=s, protocol=PROTO, tag=TAG, selector=sel, predictor=pred, k=k, rmse=p, lo=lo, hi=hi, n_models=len(models)))
    c = pd.DataFrame([r for r in rows if r["suite"] == s])
    for sel in ["none"] + SEL:
        x = c[c.selector == sel].sort_values("k")
        lab, col, mk, ls = STYLE[sel]
        ax.plot(x.k, x.rmse, color=col, marker=mk, ls=ls, label=lab, lw=1.0 if sel != "none" else 0.9)
        if sel in ("random", "emp"):
            ax.fill_between(x.k, x.lo, x.hi, color=col, alpha=0.15, lw=0)
    ab = d[d.selector == "all_but_one"]
    if len(ab):
        ax.axhline(np.sqrt((ab.rmse_z ** 2).mean()), color="#555555", lw=0.7, ls="-.", label="all other benchmarks run")
    ax.set_xscale("log"); ax.set_title(f"{LABEL[s]} (N={NB[s]}, n={len(models)})", fontsize=6.5)
    tk = [t for t in [1, 2, 4, 8, 16, 32, 64] if t <= max(ks) * 1.15]
    ax.set_xlim(0.85, max(ks) * 1.15); ax.set_xticks(tk); ax.set_xticklabels([str(t) for t in tk]); ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
for ax in axes[-1]: ax.set_xlabel("benchmarks run, k")
for ax in axes[:, 0]: ax.set_ylabel("RMSE (train-sd units)")
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=(0, 0.07, 1, 1))
os.makedirs(FIG, exist_ok=True); os.makedirs(TAB, exist_ok=True)
fig.savefig(os.path.join(FIG, f"fig1_curves_{PROTO}_{TAG}.pdf"))
pd.DataFrame(rows).to_csv(os.path.join(TAB, f"curves_{PROTO}_{TAG}.csv"), index=False)
print("wrote fig1", PROTO, TAG)
