"""Main analysis for a (arch,p,op) family. Usage: python analyze_main.py RESULT_NAME TAG
Writes results/tables/TAG_*.csv/.json and figs/TAG_*.pdf"""
import sys, json, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import *
from stats_lib import *

name, tag = sys.argv[1], sys.argv[2]
df = load(name)
if os.environ.get("GROK_MAXREP"):   # debugging only: restrict to the first k repetitions
    df = df[df.rep < int(os.environ["GROK_MAXREP"])]
fam = df[(df.lr == 1e-3) & (df.wd == 1.0) & (df.init_scale == 1.0) & (df.depth == 1) & (df.hid_mult == 1)] if len(sys.argv) < 4 else df
assert fam[["arch", "p", "op"]].drop_duplicates().shape[0] == 1
p = int(fam.p.iloc[0]); fracs = sorted(fam.frac.unique()); widths = sorted(fam.width.unique())
lab, rl = fam[~fam.rl], fam[fam.rl]
T = int(fam["Tmax"].iloc[0])
# ---- completeness assertions (planned design) ----
cnt = lab.groupby(["frac", "width"]).size(); cnt_rl = rl.groupby(["frac", "width"]).size()
print("labelled runs per (frac,width): min/max", cnt.min(), cnt.max(), " n cells", len(cnt), "of", len(fracs) * len(widths))
print("random-label runs per cell: min/max", cnt_rl.min(), cnt_rl.max(), " n cells", len(cnt_rl))
assert len(cnt) == len(fracs) * len(widths) and len(cnt_rl) == len(fracs) * len(widths), "incomplete grid"
assert cnt.nunique() == 1 and cnt_rl.nunique() == 1, "unequal reps across cells"
print("status counts:", fam.status.value_counts().to_dict(), " outcome counts (labelled):", lab.outcome.value_counts().to_dict())
assert (lab.Tmax == T).all()

# ---- per-cell table ----
rows = []
for (f, w), g in lab.groupby(["frac", "width"]):
    r = rl[np.isclose(rl.frac, f) & (rl.width == w)]
    gf = g[g.t_fit.notna()]
    lo, hi = wilson(int(g.delayed.sum()), len(g))
    rows.append(dict(frac=f, n=int(g.n_train.iloc[0]), width=w, nparams=int(g.nparams.iloc[0]), n_lab=len(g), n_rl=len(r),
                     rl_fit_rate=r.t_fit.notna().mean(), rl_median_tfit=r.t_fit.median(),
                     fit_rate=g.t_fit.notna().mean(), gen_rate=g.t_gen.notna().mean(),
                     med_va_at_fit=gf.va_at_fit.median() if len(gf) else np.nan, memfit_rate=(gf.va_at_fit < 0.5).sum() / len(g),
                     delayed_rate=g.delayed.mean(), delayed_lo=lo, delayed_hi=hi, strong_rate=g.strong.mean(),
                     med_tfit=gf.t_fit.median(), med_tgen=gf.t_gen.median() if gf.t_gen.notna().mean() > 0.5 else np.nan,
                     tgen_censored_frac=1 - g.t_gen.notna().mean(),
                     med_G=gf.G_all.median() if len(gf) else np.nan, G_censored_frac=gf.G_cens.notna().mean() if len(gf) else np.nan,
                     med_final_va=g.final_va_acc.median(), med_final_pnorm=g.final_pnorm.median()))
cell = pd.DataFrame(rows); cell.to_csv(f"{ROOT}/results/tables/{tag}_cells.csv", index=False)

# ---- thresholds and predictions ----
tab, sl = threshold_table(lab, rl, fracs, widths, p)
tab["ratio_delay_over_mem"] = tab.w_delay / tab.w_mem; tab["ratio_vfit_over_mem"] = tab.w_vfit / tab.w_mem
tab.to_csv(f"{ROOT}/results/tables/{tag}_thresholds.csv", index=False)
k, n, w_ci, per = p1_below_threshold(prep(lab), tab)
rho, rho_ci = spearman_boot(prep(lab), tab)
lls = loglog_slopes(prep(lab), tab)
summ = dict(tag=tag, p=p, T=T, n_lab_runs=len(lab), n_rl_runs=len(rl), reps_lab=int(lab.rep.nunique()), reps_rl=int(rl.rep.nunique()),
            slopes_logw_vs_logn={k: list(map(float, v)) for k, v in sl.items()},
            P1_delayed_below_half_wmem=dict(k=k, n=n, wilson=list(w_ci), per_frac=per),
            P3_spearman_G_vs_logw=[float(rho), *map(float, rho_ci)],
            P4_loglog_slopes={k: list(map(float, v)) for k, v in lls.items()})
json.dump(summ, open(f"{ROOT}/results/tables/{tag}_summary.json", "w"), indent=1, default=float)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(tab.round(2).to_string()); print(json.dumps(summ, indent=1, default=float))

# ---- figures ----
cols = plt.cm.viridis(np.linspace(0, .9, len(fracs)))
# Fig A: delay vs width per fraction
fig, axs = plt.subplots(1, len(fracs), figsize=(3.0 * len(fracs), 2.8), sharey=True)
rng = np.random.RandomState(1)
for ax, f in zip(np.atleast_1d(axs), fracs):
    ws, med, lo, hi, cs = [], [], [], [], []
    for w in widths:
        g = lab[np.isclose(lab.frac, f) & (lab.width == w) & lab.t_fit.notna()]
        if len(g) < 2: continue
        v = g.G_all.values; bs = [np.median(rng.choice(v, len(v))) for _ in range(1000)]
        ws.append(w); med.append(np.median(v)); lo.append(np.percentile(bs, 2.5)); hi.append(np.percentile(bs, 97.5)); cs.append(g.G_cens.notna().mean())
        ax.scatter([w] * len(v), v, s=6, c="gray", alpha=.35, zorder=1)
    ax.plot(ws, med, "o-", c="C0", ms=4, zorder=3); ax.fill_between(ws, lo, hi, color="C0", alpha=.25, zorder=2)
    r = tab[np.isclose(tab.frac, f)].iloc[0]
    if np.isfinite(r.w_mem): ax.axvline(r.w_mem, c="C3", ls="--", lw=1, label=r"$w_{mem}$")
    if np.isfinite(r.w_delay): ax.axvline(r.w_delay, c="C2", ls=":", lw=1.2, label=r"$w_{delay}$")
    ax.axhline(np.log10(DELAY_X), c="k", lw=.5); ax.set_xscale("log", base=2); ax.set_title(f"f={f}  (n={int(round(f*p*p))})", fontsize=9)
    ax.set_xlabel("width $w$")
np.atleast_1d(axs)[0].set_ylabel(r"$G=\log_{10}(t_{gen}/t_{fit})$"); np.atleast_1d(axs)[0].legend(fontsize=7)
plt.tight_layout(); plt.savefig(f"{ROOT}/figs/{tag}_G_vs_width.pdf"); plt.close()
# Fig B: thresholds vs n
fig, ax = plt.subplots(figsize=(3.6, 3.0))
nn_ = tab.n.values
for nm, c, m in [("w_mem", "C3", "s"), ("w_delay", "C2", "o"), ("w_strong", "C1", "^"), ("w_vfit", "C4", "v")]:
    ok = tab[nm].notna()
    ax.errorbar(nn_[ok], tab[nm][ok], yerr=[tab[nm][ok] - tab[nm + "_lo"][ok], tab[nm + "_hi"][ok] - tab[nm][ok]], fmt=m + "-", c=c, ms=4, capsize=2, label=nm.replace("_", "\\_"))
ax.set_xscale("log"); ax.set_yscale("log", base=2); ax.set_xlabel("training pairs $n$"); ax.set_ylabel("threshold width"); ax.legend(fontsize=7)
plt.tight_layout(); plt.savefig(f"{ROOT}/figs/{tag}_thresholds.pdf"); plt.close()
# Fig C: t_fit, t_gen vs width
fig, axs = plt.subplots(1, 2, figsize=(6.4, 2.8), sharey=True)
for f, c in zip(fracs, cols):
    for ax, col in zip(axs, ["t_fit", "t_gen"]):
        s = cell[np.isclose(cell.frac, f)]
        ax.plot(s.width, s["med_tfit" if col == "t_fit" else "med_tgen"], "o-", c=c, ms=3, label=f"f={f}")
for ax, t in zip(axs, [r"median $t_{fit}$", r"median $t_{gen}$ (cells with $\geq$50% reaching)"]):
    ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xlabel("width $w$"); ax.set_title(t, fontsize=8)
axs[0].set_ylabel("steps"); axs[0].legend(fontsize=6); plt.tight_layout(); plt.savefig(f"{ROOT}/figs/{tag}_times.pdf"); plt.close()
# Fig D: outcome phase diagram + RL fit-rate
fig, axs = plt.subplots(1, 2, figsize=(6.6, 2.8))
code = {"nofit": 0, "joint": 1, "delay": 2, "memonly": 3}
M = np.zeros((len(fracs), len(widths)))
for i, f in enumerate(fracs):
    for j, w in enumerate(widths):
        g = lab[np.isclose(lab.frac, f) & (lab.width == w)]
        M[i, j] = g.delayed.mean()
im = axs[0].imshow(M, origin="lower", aspect="auto", cmap="magma", vmin=0, vmax=1); axs[0].set_title("labelled: fraction delayed", fontsize=8)
R = np.array([[rl[np.isclose(rl.frac, f) & (rl.width == w)].t_fit.notna().mean() for w in widths] for f in fracs])
im2 = axs[1].imshow(R, origin="lower", aspect="auto", cmap="magma", vmin=0, vmax=1); axs[1].set_title("random labels: fraction memorised", fontsize=8)
for ax in axs:
    ax.set_xticks(range(len(widths))); ax.set_xticklabels(widths, fontsize=6, rotation=90); ax.set_yticks(range(len(fracs))); ax.set_yticklabels(fracs, fontsize=7)
    ax.set_xlabel("width $w$"); ax.set_ylabel("train fraction $f$")
plt.colorbar(im2, ax=axs, fraction=0.03); plt.savefig(f"{ROOT}/figs/{tag}_phase.pdf", bbox_inches="tight"); plt.close()
print("done")
