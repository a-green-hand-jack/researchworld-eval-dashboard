"""Table 1 (claims E, M, C1, C2): pooled paired RMSE ratio with 95% model-bootstrap interval. Pooling (stated once in the text): mean over the
benchmarks of a suite and over n in {50, 100} of 0.5 log of the MSE ratio; test models resampled jointly across the suite's benchmarks.
Block A: ratio to the random-subset mean. Block B: single-phase estimators paired with the best existing baseline (chosen by source-only inner CV);
the count is the benchmarks of the suite where the estimator is worse. Oracle pi uses the new models' labels and is a bound, not a method.
Reads results/summary/units.parquet and results/best_baseline.parquet. Writes a LaTeX tabular.
Usage: table1_main.py RESULTS_DIR OUT.tex [main|all]     main: the main-text rows; all: every baseline (appendix)"""
import sys
import pandas as pd
import heads

LABEL = {"model_only": "model-only (0 items)", "reg_random": "random subset + regression", "aipw_published": "published AIPW",
         "anchor": "anchor points", "irt_anchor": "IRT + anchor points", "metabench": "metabench-style", "strat_prop": "stratified (proportional)",
         "strat_neyman": "stratified (Neyman)", "best_baseline": "best of five baselines", "best_existing_all": "best existing method", "plugin_n": "plug-in",
         "aipw_crossfit": "cross-fitted AIPW", "twophase_uniform": r"two-phase (uniform $\pi$)",
         "twophase_neyman_shared_a0.2": r"two-phase (source-derived $\pi$)", "oracle_pi_a0.2": r"oracle $\pi$ (bound)"}
# blocks of rows, separated by a thin space; every block but the oracle competes for the bold (lowest) entry of a column, the zero-item predictor and the oracle do not
ROWS = {"main": [["model_only", "reg_random", "aipw_published", "strat_prop"], ["best_existing_all"], ["plugin_n", "aipw_crossfit"],
                 ["twophase_uniform", "twophase_neyman_shared_a0.2"], ["oracle_pi_a0.2"]],
        "all": [["model_only", "reg_random", "aipw_published"], ["anchor", "irt_anchor", "metabench", "strat_prop", "strat_neyman"], ["best_baseline", "best_existing_all"],
                ["plugin_n", "aipw_crossfit"], ["twophase_uniform", "twophase_neyman_shared_a0.2"], ["oracle_pi_a0.2"]]}
NOBOLD = ("model_only", "oracle_pi_a0.2")
PROTO = {"topk": "Extrapolation (top-$k$)", "family": "Interpolation (family holdout)", "random": "Random holdout", "family2": "Fresh family splits"}
SUITE = {"openllm": "Open LLM", "helm": "HELM"}


def wrap(lines, tabcolsep=2):
    """the table is \\input inside the report's table environment, whose caption is the report's: set the type size (8 pt, the venue's smallest) and column spacing here"""
    return "\n".join([rf"\begingroup\footnotesize\setlength{{\tabcolsep}}{{{tabcolsep}pt}}"] + lines + [r"\endgroup"]) + "\n"


def d2(x):
    """two decimals without the leading zero of values below 1 (saves width; ratios are never negative)"""
    return f"{x:.2f}".lstrip("0") if x < 1 else f"{x:.2f}"


def fmt(h, best=False, worse=False):
    if h is None: return "--"
    r = f"{h['ratio']:.2f}"
    s = (r"\textbf{" + r + "}" if best else r) + f" [{d2(h['lo'])},{d2(h['hi'])}]"
    return s + (f" {h['worse']}/{h['nb']}" if worse else "")


def main(results, out, kind="main", protocols=("topk", "family"), B=1000):
    rows = ROWS[kind]; H = heads.Heads(results, B=B); ns = (50, 100)
    cols = [(p, s) for p in protocols for s in SUITE]
    res = {(m, c): H.headline(c[0], c[1], m, "random_mean", ns) for r in rows for m in r for c in cols}
    low = {c: min(res[(m, c)]["ratio"] for r in rows for m in r if m not in NOBOLD and res[(m, c)]) for c in cols}
    L = [r"\begin{tabular}{l" + "c" * len(cols) + "}", r"\toprule",
         " & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{PROTO[p]}}}" for p in protocols) + r" \\",
         " & " + " & ".join(SUITE[s] for _, s in cols) + r" \\", r"\midrule",
         rf"\multicolumn{{{len(cols)+1}}}{{l}}{{\emph{{RMSE ratio to the random-subset mean (lower is better)}}}} \\"]
    for k, r in enumerate(rows):
        if k: L.append(r"\addlinespace[2pt]")
        for m in r:
            L.append(LABEL[m] + " & " + " & ".join(fmt(res[(m, c)], best=res[(m, c)] is not None and m not in NOBOLD and abs(res[(m, c)]["ratio"] - low[c]) < 1e-12) for c in cols) + r" \\")
    ests = [("plugin_n", "plug-in"), ("aipw_crossfit", "cross-fitted AIPW")]
    REFS = [("best_existing_all", "best existing method")]
    if kind == "all": REFS = [("best_baseline", "best of the five baselines")] + REFS
    for ref, rn in REFS:
        L += [r"\midrule", rf"\multicolumn{{{len(cols)+1}}}{{l}}{{\emph{{RMSE ratio to the {rn}; benchmarks where the estimator is worse}}}} \\"]
        for est, nm in ests:
            L.append(nm + " & " + " & ".join(fmt(H.headline(p, s, est, ref, ns), worse=True) for p, s in cols) + r" \\")
        if "family" in protocols:   # confirmation on fresh family splits (analysis Addendum A3), under the interpolation columns only
            for est, nm in (ests if kind == "all" else ests[:1]):
                cells = [fmt(H.headline("family2", s, est, ref, ns), worse=True) if p == "family" else "" for p, s in cols]
                L.append(nm + ", fresh family splits & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(out, "w").write(wrap(L))


if __name__ == "__main__":
    main(*sys.argv[1:3], *sys.argv[3:4])
