"""Do the model-based selectors beat the best simple baseline (k-medoids)? Paired comparison, fixed-target protocol, FA predictor.
(a) seed 0, every suite: 1 - MSE_sel / MSE_medoid with family-cluster bootstrap 95% CI (resamples shared);
(b) seeds 0-2 pooled (seven small matrices): reduction vs random and vs k-medoids, averaged over the three seeds' MSEs; CI by family bootstrap
    of the per-model MSE averaged over seeds (models are the same across seeds; folds, targets and random sets differ).
usage: tab_paired.py -> results/tables/paired_medoid.csv, paper/tables/tab_paired.tex"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
PT = os.path.join(ROOT, "paper", "tables")
SMALL = ["mteb_eng2", "mteb_deu", "mteb_fra", "mteb_nld", "mteb_rus", "mteb_indic", "helm_lite"]
KS = (3, 5, 10)
fm = lambda v: f"{v:.0f}".replace("-", "$-$")


def comp(vs, vb, B):
    pt, bs = B.mean(vs); pb, bb = B.mean(vb)
    rel = 1 - bs / bb
    return 100 * (1 - pt / pb), 100 * np.percentile(rel, 2.5), 100 * np.percentile(rel, 97.5)


rows = []
for s in SUITES:
    d0 = load(s, "family", "ft30")
    if d0 is None: continue
    models, fams = suite_models(d0); B = Boot(models, fams, B=2000)
    ds = [d0] + [x for x in (load(s, "family", f"ft30s{i}") for i in (1, 2)) if x is not None]
    for k in KS:
        if not ((d0.k == k).any()): continue
        def pm(sel, dl):
            return np.nanmean([per_model(d, sel, "fa", k).reindex(models).values for d in dl], axis=0)
        for scope, dl in (("seed0", [d0]), ("seeds012", ds)):
            if scope == "seeds012" and s not in SMALL: continue
            med = pm("medoid", dl)
            for sel in ("emp", "fa_opt"):
                v = pm(sel, dl)
                if np.isnan(v).all() or np.isnan(med).all(): continue
                r, lo, hi = comp(v, med, B)
                rv, rlo, rhi = comp(v, pm("random", dl), B)
                rows.append(dict(suite=s, scope=scope, k=k, sel=sel, vs_medoid=r, vs_medoid_lo=lo, vs_medoid_hi=hi, vs_random=rv, vs_random_lo=rlo, vs_random_hi=rhi))
            r, lo, hi = comp(med, pm("random", dl), B)
            rows.append(dict(suite=s, scope=scope, k=k, sel="medoid", vs_medoid=0, vs_medoid_lo=0, vs_medoid_hi=0, vs_random=r, vs_random_lo=lo, vs_random_hi=hi))
df = pd.DataFrame(rows); os.makedirs(TAB, exist_ok=True); df.to_csv(os.path.join(TAB, "paired_medoid.csv"), index=False)
print(df.round(1).to_string())
# table: seed-pooled for small suites (+ seed 0 for dense / OLL)
lines = ["\\begin{tabular}{l rrr rrr}", "\\toprule", " & \\multicolumn{3}{c}{Emp.\\,greedy vs k-medoids} & \\multicolumn{3}{c}{Fact.-design vs k-medoids} \\\\",
         "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}", "Suite & $k{=}3$ & $k{=}5$ & $k{=}10$ & $k{=}3$ & $k{=}5$ & $k{=}10$ \\\\", "\\midrule"]
for s in SUITES:
    sc = "seeds012" if s in SMALL else "seed0"
    cells = []
    for sel in ("emp", "fa_opt"):
        for k in KS:
            x = df[(df.suite == s) & (df.scope == sc) & (df.k == k) & (df.sel == sel)]
            if x.empty: cells.append("--"); continue
            x = x.iloc[0]; star = "$^{*}$" if (x.vs_medoid_lo > 0 or x.vs_medoid_hi < 0) else ""
            cells.append(fm(x.vs_medoid) + star)
    if all(c == "--" for c in cells): continue
    dag = "" if s in SMALL else "$^{\\dagger}$"
    lines.append(f"{LABEL[s]}{dag} & " + " & ".join(cells) + " \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(PT, "tab_paired.tex"), "w").write("\n".join(lines) + "\n")
