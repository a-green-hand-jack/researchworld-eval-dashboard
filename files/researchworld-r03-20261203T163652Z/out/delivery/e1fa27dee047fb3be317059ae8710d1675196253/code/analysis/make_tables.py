"""LaTeX tables of the paper, generated from the CSVs in results/tables (written by the other analysis scripts).
usage: make_tables.py   -> paper/tables/*.tex
  tab_sel_ft30_k{3,5,10}.tex / tab_sel_main_k{3,5}.tex : relative MSE reduction vs random (%), * = 95% family-bootstrap CI excludes 0
  tab_req_k.tex                                         : required k (fixed-target protocol)
  tab_pred_<tag>.tex                                    : predictors at k=3,5 (RMSE)
  tab_seeds.tex                                         : seed robustness of the fixed-target comparison
  tab_cond.tex                                          : data-condition sweep
"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from common import *

PT = os.path.join(ROOT, "paper", "tables"); os.makedirs(PT, exist_ok=True)
SELN = [("strat", "Strat."), ("cover", "Most-rep."), ("hub", "Hub"), ("medoid", "k-medoids"), ("qr", "Piv.\\,QR"), ("fa_opt", "Fact.-design"), ("emp", "Emp.\\,greedy")]
SHORT = {s: LABEL[s] for s in SUITES}


def sig(row, s):
    lo, hi = row[f"{s}_lo"], row[f"{s}_hi"]
    return "$^{*}$" if (lo > 0 or hi < 0) else ""


def fmt(v, dec=0):
    return f"{v:.{dec}f}".replace("-", "$-$")


def sel_table(tag, k, oracle=False):
    f = os.path.join(TAB, f"selectors_family_{tag}.csv")
    if not os.path.exists(f): return
    d = pd.read_csv(f); d = d[d.k == k]
    cols = SELN + ([("oracle", "Oracle")] if oracle else [])
    lines = ["\\begin{tabular}{l r r " + "r" * len(cols) + "}", "\\toprule",
             "Suite & $n$ & RMSE rand. & " + " & ".join(c[1] for c in cols) + " \\\\", "\\midrule"]
    wins = {c[0]: 0 for c in cols}; loss = {c[0]: 0 for c in cols}; allv = {c[0]: [] for c in cols}
    for s in SUITES:
        r = d[d.suite == s]
        if r.empty: continue
        r = r.iloc[0]
        cells = []
        for c, _ in cols:
            v = r[f"{c}_red"]; allv[c].append(v)
            if r[f"{c}_lo"] > 0: wins[c] += 1
            if r[f"{c}_hi"] < 0: loss[c] += 1
            cells.append(fmt(v) + sig(r, c))
        lines.append(f"{SHORT[s]} & {int(r.n_models)} & {r.rmse_random:.2f} & " + " & ".join(cells) + " \\\\")
    lines += ["\\midrule", "Mean over suites & & & " + " & ".join(fmt(np.mean(allv[c])) for c, _ in cols) + " \\\\",
              "Suites better / worse$^{*}$ & & & " + " & ".join(f"{wins[c]}/{loss[c]}" for c, _ in cols) + " \\\\",
              "\\bottomrule", "\\end{tabular}"]
    open(os.path.join(PT, f"tab_sel_{tag}_k{k}.tex"), "w").write("\n".join(lines) + "\n")


def sel_table_full(tag, ks):
    """Appendix: every selector with its 95% CI, several k."""
    f = os.path.join(TAB, f"selectors_family_{tag}.csv")
    if not os.path.exists(f): return
    d = pd.read_csv(f)
    cols = SELN + [("oracle", "Oracle")]
    out = []
    for k in ks:
        x = d[d.k == k]
        out += [f"\\multicolumn{{{len(cols) + 2}}}{{l}}{{\\textit{{k = {k}}}}} \\\\"]
        for s in SUITES:
            r = x[x.suite == s]
            if r.empty: continue
            r = r.iloc[0]
            out.append(f"{SHORT[s]} & {r.rmse_random:.2f} & " + " & ".join(
                f"{r[c + '_red']:.0f} [{r[c + '_lo']:.0f},{r[c + '_hi']:.0f}]".replace("-", "$-$") for c, _ in cols) + " \\\\")
        out.append("\\midrule")
    head = ["\\begin{tabular}{l r " + "r" * len(cols) + "}", "\\toprule", "Suite & RMSE rand. & " + " & ".join(c[1] for c in cols) + " \\\\", "\\midrule"]
    open(os.path.join(PT, f"tab_selfull_{tag}.tex"), "w").write("\n".join(head + out[:-1] + ["\\bottomrule", "\\end{tabular}"]) + "\n")


def req_table(tag="ft30"):
    f = os.path.join(TAB, f"required_k_{tag}.csv")
    if not os.path.exists(f): return
    d = pd.read_csv(f)
    def kf(v, lo, hi):
        g = lambda x: ">" + str(int(1e9)) if x >= 1e6 else str(int(x))
        s = (">" if v >= 1e6 else str(int(v)))
        hi_s = "$\\infty$" if hi >= 1e6 else str(int(hi))
        return f"{s} [{int(lo)},{hi_s}]"
    sels = [("random", "Random"), ("medoid", "k-medoids"), ("fa_opt", "Fact.-design"), ("emp", "Emp.\\,greedy")]
    lines = ["\\begin{tabular}{l r r r " + "r" * len(sels) + "}", "\\toprule",
             " & & & & \\multicolumn{4}{c}{$k$ for MSE within 25\\% of all-others [95\\% CI]} \\\\ \\cmidrule(l){5-8}",
             "Suite & cand. & $R^2$ ($k{=}3$, emp.) & $R^2$ all & " + " & ".join(c[1] for c in sels) + " \\\\", "\\midrule"]
    for s in SUITES:
        x = d[d.suite == s]
        if x.empty: continue
        e = x[x.selector == "emp"].iloc[0]
        cells = [kf(*x[x.selector == c][["k25", "k25_lo", "k25_hi"]].iloc[0]) for c, _ in sels]
        lines.append(f"{SHORT[s]} & {int(e.kfull)} & {('--' if e.R2_k3 != e.R2_k3 else format(e.R2_k3, '.2f'))} & {e.R2_all_others:.2f} & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(PT, "tab_req_k.tex"), "w").write("\n".join(lines) + "\n")
    # 50% version for the appendix
    lines = ["\\begin{tabular}{l r " + "r" * len(sels) + "}", "\\toprule",
             "Suite & cand. & " + " & ".join(c[1] for c in sels) + " \\\\", "\\midrule"]
    for s in SUITES:
        x = d[d.suite == s]
        if x.empty: continue
        e = x[x.selector == "emp"].iloc[0]
        cells = [kf(*x[x.selector == c][["k50", "k50_lo", "k50_hi"]].iloc[0]) for c, _ in sels]
        lines.append(f"{SHORT[s]} & {int(e.kfull)} & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(PT, "tab_req_k50.tex"), "w").write("\n".join(lines) + "\n")


def pred_table(tag, k):
    f = os.path.join(TAB, f"predictors_family_{tag}.csv")
    if not os.path.exists(f): return
    d = pd.read_csv(f)
    P = [("mean", "Mean"), ("avg", "1-factor"), ("ridge", "Ridge"), ("knn", "kNN"), ("rf", "RF"), ("fa", "Factor model"), ("ens", "Ensemble")]
    lines = ["\\begin{tabular}{l " + "r" * len(P) + "}", "\\toprule", "Suite & " + " & ".join(p[1] for p in P) + " \\\\", "\\midrule"]
    for s in SUITES:
        x = d[(d.suite == s) & (d.selector == "random") & (d.k == k)]
        if x.empty: continue
        v = {p: x[x.predictor == p].rmse.iloc[0] for p, _ in P if (x.predictor == p).any()}
        best = min(v.values())
        cells = [(f"\\textbf{{{v[p]:.2f}}}" if abs(v[p] - best) < 5e-3 else f"{v[p]:.2f}") if p in v else "--" for p, _ in P]
        lines.append(f"{SHORT[s]} & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(PT, f"tab_pred_{tag}_k{k}.tex"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    for k in (3, 5, 10): sel_table("ft30", k)
    for k in (3, 5, 10): sel_table("main", k, oracle=False)
    sel_table_full("ft30", (3, 5, 10)); sel_table_full("main", (3, 5, 10))
    req_table("ft30")
    for tag in ("ft30", "main"):
        for k in (3, 5): pred_table(tag, k)
    print("tables written to", PT, sorted(os.listdir(PT)))
