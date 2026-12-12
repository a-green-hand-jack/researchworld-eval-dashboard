"""Robustness tables of the fixed-target comparison.
(a) selection benefit under each predictor (FA, kNN, RF, ensemble): relative MSE reduction of a selector against random S, same predictor;
(b) seed robustness: the FA-predictor reduction of k-medoids / factor-design / empirical greedy over three seeds (folds, targets, random sets) on the seven small matrices;
(c) rank ablation: RMSE with the factor-model rank fixed (1,2,3,5) vs chosen by CV, three suites.
usage: tab_robust.py -> results/tables/{pred_selection,seeds,rank_ablation}.csv, paper/tables/tab_{predsel,seeds,rank}.tex
Predictions of non-random selectors for non-FA predictors exist for the first 5 random draws only (see run_experiment.py)."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
PT = os.path.join(ROOT, "paper", "tables"); os.makedirs(PT, exist_ok=True); os.makedirs(TAB, exist_ok=True)
SMALL = ["mteb_eng2", "mteb_deu", "mteb_fra", "mteb_nld", "mteb_rus", "mteb_indic", "helm_lite"]
SELS = ["medoid", "fa_opt", "emp"]
SN = {"medoid": "k-medoids", "fa_opt": "Fact.-design", "emp": "Emp.\\,greedy"}
fm = lambda v: f"{v:.0f}".replace("-", "$-$")


def reduction(d, sel, pred, k, models, B, nrep=None):
    """1 - MSE_sel / MSE_random(same predictor), both restricted to the models/reps that have `pred` for `sel`; CI by paired family bootstrap."""
    x = d[(d.k == k) & (d.predictor == pred) & d.selector.isin([sel, "random"])]
    if sel != "random" and pred != "fa":
        x = x[x.rep < 5]                    # non-FA predictions of non-random selectors exist for reps < 5 only
    a = x[x.selector == sel].groupby("model").mse_z.mean().reindex(models).values
    b = x[x.selector == "random"].groupby("model").mse_z.mean().reindex(models).values
    if np.isnan(a).all() or np.isnan(b).all(): return None
    ok = ~(np.isnan(a) | np.isnan(b))
    # bootstrap over families with the models of the others dropped
    m2 = [m for m, o in zip(models, ok) if o]
    B2 = Boot(m2, {m: fams_of[m] for m in m2}, B=2000)
    pa, ba = B2.mean(a[ok]); pb, bb = B2.mean(b[ok])
    rel = 1 - ba / bb
    return 100 * (1 - pa / pb), 100 * np.percentile(rel, 2.5), 100 * np.percentile(rel, 97.5)


# ---- (a) predictors x selectors
rows = []
for s in SUITES:
    d = load("%s" % s, "family", "ft30")
    if d is None or "ens" not in set(d.predictor): continue
    models, fams_of = suite_models(d)
    for k in (3, 5, 10):
        for pred in ("fa", "knn", "rf", "ens"):
            base = d[(d.k == k) & (d.predictor == pred) & (d.selector == "random")].groupby("model").mse_z.mean()
            for sel in SELS:
                r = reduction(d, sel, pred, k, models, None)
                if r is None: continue
                rows.append(dict(suite=s, k=k, predictor=pred, selector=sel, red=r[0], lo=r[1], hi=r[2], rmse_random=float(np.sqrt(base.mean()))))
ps = pd.DataFrame(rows); ps.to_csv(os.path.join(TAB, "pred_selection.csv"), index=False)
if len(ps):
    for k in (3, 5):
        lines = ["\\begin{tabular}{l " + "r" * 12 + "}", "\\toprule",
                 " & " + " & ".join(f"\\multicolumn{{3}}{{c}}{{{n}}}" for n in ("Factor model", "kNN", "RF", "Ensemble")) + " \\\\",
                 " ".join(f"\\cmidrule(lr){{{2 + 3 * i}-{4 + 3 * i}}}" for i in range(4)),
                 "Suite & " + " & ".join("med. & des. & emp." for _ in range(4)) + " \\\\", "\\midrule"]
        for s in SUITES:
            cells = []
            for pred in ("fa", "knn", "rf", "ens"):
                for sel in SELS:
                    x = ps[(ps.suite == s) & (ps.k == k) & (ps.predictor == pred) & (ps.selector == sel)]
                    if x.empty: cells.append("--"); continue
                    x = x.iloc[0]; star = "$^{*}$" if (x.lo > 0 or x.hi < 0) else ""
                    cells.append(fm(x.red) + star)
            if all(c == "--" for c in cells): continue
            lines.append(f"{LABEL[s]} & " + " & ".join(cells) + " \\\\")
        lines += ["\\bottomrule", "\\end{tabular}"]
        open(os.path.join(PT, f"tab_predsel_k{k}.tex"), "w").write("\n".join(lines) + "\n")

# ---- (b) seeds
rows = []
for s in SMALL:
    for seed, tag in ((0, "ft30"), (1, "ft30s1"), (2, "ft30s2")):
        d = load(s, "family", tag)
        if d is None: continue
        models, fams_of = suite_models(d)
        for k in (3, 5, 10):
            for sel in SELS:
                r = reduction(d, sel, "fa", k, models, None)
                if r is None: continue
                rows.append(dict(suite=s, seed=seed, k=k, selector=sel, red=r[0], lo=r[1], hi=r[2]))
sd = pd.DataFrame(rows); sd.to_csv(os.path.join(TAB, "seeds.csv"), index=False)
if len(sd):
    lines = ["\\begin{tabular}{l l " + "r" * 6 + "}", "\\toprule", " & & \\multicolumn{3}{c}{$k=3$} & \\multicolumn{3}{c}{$k=5$} \\\\",
             "\\cmidrule(lr){3-5}\\cmidrule(lr){6-8}", "Suite & seed & " + " & ".join(["med.", "des.", "emp."] * 2) + " \\\\", "\\midrule"]
    for s in SMALL:
        for seed in (0, 1, 2):
            cells = []
            for k in (3, 5):
                for sel in SELS:
                    x = sd[(sd.suite == s) & (sd.seed == seed) & (sd.k == k) & (sd.selector == sel)]
                    cells.append(fm(x.red.iloc[0]) + ("$^{*}$" if (x.lo.iloc[0] > 0 or x.hi.iloc[0] < 0) else "") if len(x) else "--")
            lines.append((LABEL[s] if seed == 0 else "") + f" & {seed} & " + " & ".join(cells) + " \\\\")
        lines.append("\\midrule")
    lines[-1] = "\\bottomrule"; lines.append("\\end{tabular}")
    open(os.path.join(PT, "tab_seeds.tex"), "w").write("\n".join(lines) + "\n")

# ---- (c) rank ablation (FA predictor, random S and empirical greedy; fixed rank vs CV rank)
rows = []
for s in ("mteb_eng2", "mteb_fra", "mteb_rus"):
    for tag, lab in (("ft30rk1", "1"), ("ft30rk2", "2"), ("ft30rk3", "3"), ("ft30rk5", "5"), ("ft30", "CV")):
        d = load(s, "family", tag)
        if d is None: continue
        models, fams_of = suite_models(d)
        for k in (3, 5, 10):
            for sel in ("random", "medoid", "fa_opt", "emp"):
                v = per_model(d, sel, "fa", k).reindex(models).values
                if np.isnan(v).all(): continue
                rows.append(dict(suite=s, rank=lab, k=k, selector=sel, rmse=float(np.sqrt(np.mean(v)))))
rk = pd.DataFrame(rows); rk.to_csv(os.path.join(TAB, "rank_ablation.csv"), index=False)
if len(rk):
    for k in (3, 10):
        lines = ["\\begin{tabular}{l l " + "r" * 5 + "}", "\\toprule", "Suite & selector & r=1 & r=2 & r=3 & r=5 & CV \\\\", "\\midrule"]
        for s in ("mteb_eng2", "mteb_fra", "mteb_rus"):
            for sel in ("random", "medoid", "fa_opt", "emp"):
                cells = []
                for lab in ("1", "2", "3", "5", "CV"):
                    x = rk[(rk.suite == s) & (rk["rank"] == lab) & (rk.k == k) & (rk.selector == sel)]
                    cells.append(f"{x.rmse.iloc[0]:.3f}" if len(x) else "--")
                lines.append((LABEL[s] if sel == "random" else "") + f" & {SN.get(sel, 'random')} & " + " & ".join(cells) + " \\\\")
            lines.append("\\midrule")
        lines[-1] = "\\bottomrule"; lines.append("\\end{tabular}")
        open(os.path.join(PT, f"tab_rank_k{k}.tex"), "w").write("\n".join(lines) + "\n")
print("done"); print(ps.round(1).to_string() if len(ps) else "no pred_selection"); print(sd.round(1).to_string() if len(sd) else "no seeds"); print(rk.round(3).to_string() if len(rk) else "no rank")
