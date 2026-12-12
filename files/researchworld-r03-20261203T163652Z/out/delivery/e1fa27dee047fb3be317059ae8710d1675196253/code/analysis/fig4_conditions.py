"""Fig. 4: how the conclusions depend on the data conditions.
(a) history size M (rows of the training matrix kept), (b) share of training cells made missing, (c) split type:
family-grouped vs random vs (Open LLM Leaderboard only) temporal.  Metric: RMSE at k=5 (k=3 for HELM Lite and OLL) of the FA
predictor under random / k-medoids / empirical-greedy selection. Writes figures/fig4_conditions.pdf, results/tables/conditions.csv."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
SELS = ["random", "medoid", "emp"]
KFOR = {s: 5 for s in SUITES}; KFOR["helm_lite"] = 3; KFOR["oll"] = 3
rows = []
def add(s, proto, tag, cond, val, Mtrain=None):
    d = load(s, proto, tag)
    if d is None: return
    models, fams = suite_models(d); B = Boot(models, fams, B=1000); k = KFOR[s]
    for sel in SELS + ["none"]:
        p = "mean" if sel == "none" else "fa"
        v = per_model(d, sel, p, k).reindex(models).values
        pt, lo, hi = B.ci(v, tf=np.sqrt)
        rows.append(dict(suite=s, protocol=proto, tag=tag, cond=cond, value=val, selector=sel, k=k, rmse=pt, lo=lo, hi=hi, n_models=len(models)))
# history size: full training set size of a fold is ~(1-1/10) of all models; 'full' = no cap
for s, caps in [("mteb_eng2", [20, 40, 60]), ("mteb_dense", [30, 60, 100])]:
    for c in caps: add(s, "family", f"m{c}", "M", c)
    add(s, "family", "main", "M", 999)
for s, qs in [("mteb_eng2", [0.2, 0.4, 0.6]), ("mteb_dense", [0.2, 0.4, 0.6])]:
    add(s, "family", "main", "q", 0.0)
    for q in qs: add(s, "family", f"q{q}", "q", q)
for s in SUITES:
    add(s, "family", "main", "split", "family"); add(s, "random", "main", "split", "random")
add("oll", "temporal", "main", "split", "temporal")
df = pd.DataFrame(rows); os.makedirs(TAB, exist_ok=True); df.to_csv(os.path.join(TAB, "conditions.csv"), index=False)
fig, ax = plt.subplots(1, 3, figsize=(5.5, 2.1), gridspec_kw=dict(width_ratios=[1, 1, 1.7]))
LS = {"mteb_eng2": "-", "mteb_dense": "--"}
for a_, cond, xl in [(ax[0], "M", "training models M (cap)"), (ax[1], "q", "training cells missing")]:
    for s in ["mteb_eng2", "mteb_dense"]:
        for sel in SELS:
            x = df[(df.cond == cond) & (df.suite == s) & (df.selector == sel)].copy()
            if x.empty: continue
            xs = x.value.astype(float)
            if cond == "M": xs = xs.where(xs < 999, np.nan)
            x = x.assign(xv=xs).sort_values("value", key=lambda v: v.astype(float))
            xv = np.where(x.xv.isna(), x.xv.max() * 1.25 if x.xv.notna().any() else 0, x.xv)
            lab, col, mk, _ = STYLE[sel]
            a_.plot(xv, x.rmse, color=col, marker=mk, ls=LS[s], label=f"{lab}" if s == "mteb_eng2" else None)
    a_.set_xlabel(xl)
ax[0].set_ylabel("RMSE at k=5 (train-sd units)")
ax[0].set_title("(a) history size", fontsize=6.5); ax[1].set_title("(b) missing history cells", fontsize=6.5)
# (c) split type: RMSE under the random split (all matrices but MTEB-dense, which has no random-split run) and, for the
# Open LLM Leaderboard only, the temporal split, each as a ratio to the family-grouped split on the same matrix.
c = df[df.cond == "split"]
cats = [(s, "random") for s in SUITES] + [("oll", "temporal")]
ABBR = {"mteb_eng2": "eng", "mteb_dense": "dense", "mteb_deu": "deu", "mteb_fra": "fra", "mteb_nld": "nld", "mteb_rus": "rus",
        "mteb_indic": "Indic", "helm_lite": "HELM", "oll": "OLL"}  # MTEB suites by language; OLL = Open LLM Leaderboard
names = [ABBR[s] for s in SUITES] + ["OLL temporal"]
xs = np.arange(len(cats)); w = 0.38
for i, sel in enumerate(["random", "emp"]):
    r = []
    for s, split in cats:
        a1 = c[(c.suite == s) & (c.selector == sel) & (c.value == "family")].rmse; a2 = c[(c.suite == s) & (c.selector == sel) & (c.value == split)].rmse
        r.append(a2.iloc[0] / a1.iloc[0] if len(a1) and len(a2) else np.nan)
    ax[2].bar(xs + (i - 0.5) * w, r, w, color=STYLE[sel][1], label=STYLE[sel][0] + " selection")
nd = cats.index(("mteb_dense", "random"))
ax[2].text(nd, 0.04, "no run", rotation=90, ha="center", va="bottom", fontsize=5.5, color="#555555")
ax[2].axhline(1, color="#555555", lw=0.6); ax[2].set_ylim(0, 1.7)
ax[2].set_xticks(xs); ax[2].set_xticklabels(names, rotation=45, ha="right", fontsize=5.5)
ax[2].set_ylabel("RMSE / RMSE, family split", fontsize=6.5); ax[2].set_title("(c) random split; temporal split (OLL)", fontsize=6.5)
ax[2].legend(frameon=False, fontsize=5.5, loc="upper left", ncol=1)
h, l = ax[0].get_legend_handles_labels()
from matplotlib.lines import Line2D
h += [Line2D([], [], color="#555555", ls="-"), Line2D([], [], color="#555555", ls="--")]; l += ["MTEB(eng,v2) (a,b)", "MTEB-dense (a,b)"]
fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=5.8, bbox_to_anchor=(0.5, -0.01), columnspacing=1.0, handlelength=1.6)
fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(os.path.join(FIG, "fig4_conditions.pdf"))
print(df[df.cond != "split"].pivot_table(index=["suite", "cond", "value"], columns="selector", values="rmse").round(3).to_string())
