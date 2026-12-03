"""T3: which method ran where. usage: t3_methods_run.py RESULTS_DIR OUT.tex
Reads method_runs.csv (per bench, split, fold, method: ran, reason_not_run) and method_table.csv (simplification)."""
import sys, pathlib
import pandas as pd

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
mr = pd.read_csv(res / "method_runs.csv"); mt = pd.read_csv(res / "method_table.csv")
mr["reason_not_run"] = mr.reason_not_run.fillna("")
mr["planned"] = ~mr.reason_not_run.str.startswith("not planned")
mr.loc[mr.method == "pub", "method"] = "published (unnamed, unfinished)"
NAME = {"core": "core: designs $\\times$ predictors", "cf": "strict cross-fit (ablation)", "anchor": "Anchor Points", "dopt": "double-optimize",
        "lasso": "Lasso", "metalite": "metabench-lite", "pcaproj": "PCA projection", "pirt": "pIRT (own fit)", "sortsearch": "sort-and-search"}
ORDER = ["core", "cf", "anchor", "pirt", "metalite", "dopt", "lasso", "pcaproj", "sortsearch"]
PUB = {"anchor", "dopt", "lasso", "metalite", "pcaproj", "pirt", "sortsearch"}
unfinished = mr[mr.method == "published (unnamed, unfinished)"]
SIMP = {r.method.split("/")[1]: r.simplification for r in mt.itertuples() if isinstance(r.simplification, str) and r.method.startswith("pub/")}
SIMP["cf"] = "ran on random fold 0, top, family-out, size-out"
SIMP["core"] = "all splits, 13 benchmarks"
def esc(t): return t.replace("mmlu_pro", "MMLU-Pro").replace("&", "\\&").replace("_", "\\_").replace("%", "\\%")
tex = ["\\begingroup\\footnotesize", "\\begin{tabular}{@{}lp{2.3in}rl@{}}", "\\toprule", "method & note (simplification) & ran / planned & not run \\\\", "\\midrule"]
for m in ORDER:
    d = mr[mr.method == m]
    pl = d[d.planned]
    if m == "cf":      # planned for every cell of the core run; the cells it was not run on are named, not hidden
        pl = d.copy(); pl["planned"] = True
    miss = pl[~pl.ran]
    nb = pl.bench.nunique(); nrun = pl[pl.ran].bench.nunique()
    nmiss = set(miss.bench)
    ntot = len(pl)
    if m in PUB and len(unfinished):                      # unfinished cells were logged under one unnamed `pub` row
        nmiss |= set(unfinished.bench); ntot += len(unfinished)
    if m == "cf":
        rf = miss[(miss.split == "random") & (miss.fold != 0)]; pool = miss[miss.split.str.startswith("pool")]
        nr = f"random folds 1--4 ({len(rf)}), pool-size splits ({len(pool)})"
        assert len(rf) + len(pool) == len(miss)
    else:
        nr = ", ".join(sorted(esc(b) + (" (not finished)" if b in set(unfinished.bench) else "") for b in nmiss)) or "--"
    tex.append(f"{NAME[m]} & {esc(SIMP.get(m, ''))} & {int(pl.ran.sum())} / {ntot} & {nr} \\\\")
tex += ["\\bottomrule", "\\end{tabular}", "\\endgroup"]
pathlib.Path(out).write_text("\n".join(tex) + "\n")
print("wrote", out, "| units = (benchmark, split, fold) cells; planned excludes 'not planned for this split'")
print(open(out).read())
