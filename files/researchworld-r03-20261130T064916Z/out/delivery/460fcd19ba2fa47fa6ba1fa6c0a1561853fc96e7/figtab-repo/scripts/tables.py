"""Tables T1-T3 (+ appendix companions) as LaTeX tabular fragments (booktabs, no caption, no table environment).

tab_data      T1  matrices used. M, N, observed fraction: block A/E/B from experiment-repo `blocks.get_block/get_sparse`
                  (checked 2026-12, see figures/README.md); OLL/HELM/LiveBench from results/logs/analyze_e6.py.log
                  (models, N) and src/llm_boards.py (`_dense`: complete matrices). Held-out counts are cross-checked
                  with the n_models columns of the CSVs.
tab_primary   T2  pre-declared primary family, selectors vs random (FA), e1_{A,E}_primary_selectors.csv
tab_primary_methods  e1_{A,E}_primary_methods.csv (FA minus ridge/kNN/trees at random S)
tab_primary_e3       e3_group_primary.csv, e3_cost_{A,E}_primary.csv
tab_llm       T3  other leaderboards, e6_*_mse.csv and e6_paired.csv
"""
import os
from common import *

FOOT = r"\footnotesize" + "\n"


def num(x, d=3):
    s = f"{abs(x):.{d}f}"
    if float(s) == 0:
        return s
    return (r"$-$" if x < 0 else "") + s


def num2(x, d=3):  # signed, for differences: always shows the sign
    s = f"{abs(x):.{d}f}"
    return (r"$-$" if x < 0 else "$+$") + s


def ci(lo, hi, d=3):
    return f"[{num2(lo, d)}, {num2(hi, d)}]"


def pval(p):
    return "$<$.001" if p < 0.001 else f"{p:.3f}"[1:] if p < 1 else "1"


def cnum(x, d=3):  # compact: no leading zero, minus sign only
    s = f"{abs(x):.{d}f}"
    s = s[1:] if s.startswith("0.") else s
    return (r"$-$" if x < 0 and float(f"{abs(x):.{d}f}") != 0 else "") + s


def cci(lo, hi, d=3):
    return f"({cnum(lo, d)}, {cnum(hi, d)})"


def write(name, body):
    path = os.path.join(OUT_TAB, name + ".tex")
    with open(path, "w") as f:
        f.write(body)
    print("wrote", path)


# ---------------------------------------------------------------- T1
def tab_data():
    ca = read("e1_A_curves.csv"); ce = read("e1_E_curves.csv")
    assert ca.n_models.iloc[0] == 95 and ce.n_models.iloc[0] == 82
    b = read("e2_B_selector_vs_random.csv")
    assert b.n.max() == 323
    assert read("e6_paired.csv").shape[0] > 0
    rows = [
        ("MTEB, block A", 95, 177, "1.00", "main: dense block, all experiments"),
        ("MTEB, block E", 82, 68, "1.00", "English tasks only; second dense block"),
        ("MTEB, setting B", 323, 505, "0.34", "sparse matrix with availability constraint"),
        ("Open LLM Leaderboard", "4576", 6, "1.00", "other leaderboard, $k\\le 3$"),
        ("HELM Lite v1.13.0", 90, 10, "1.00", "other leaderboard, $k\\le 5$"),
        ("LiveBench", 158, 5, "1.00", "other leaderboard, $k\\le 2$"),
    ]
    t = FOOT + "\\begin{tabular}{@{}lrrrl@{}}\n\\toprule\nMatrix & $M$ models & $N$ tasks & observed & role in the paper \\\\\n\\midrule\n"
    for r in rows:
        t += " & ".join(str(c) for c in r) + " \\\\\n"
    t += "\\bottomrule\n\\end{tabular}\n"
    write("tab_data", t)


# ---------------------------------------------------------------- T2 and companions
SELN = {"aopt": "A-opt", "aopt_comp": "A-opt-comp", "greedy_ridge": "greedy-ridge", "kmedoids": "k-medoids", "pivqr": "pivoted QR"}


def tab_primary():
    ns = {"A": 95, "E": 82}
    t = FOOT + "\\begin{tabular}{@{}l@{\\hspace{6pt}}" + "l@{\\hspace{3pt}}r@{\\hspace{6pt}}" * 3 + "@{}}\n\\toprule\n"
    t += " & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{$k={k}$}}" for k in (3, 10, 20)) + " \\\\\n"
    t += "\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\n"
    t += "selector & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ \\\\\n"
    for blk in "AE":
        d = read(f"e1_{blk}_primary_selectors.csv")
        d = d[d.method == "fa"].set_index(["selector", "k"])
        t += "\\midrule\n" + f"\\multicolumn{{7}}{{@{{}}l}}{{\\textit{{block {blk}, {ns[blk]} held-out models}}}} \\\\\n"
        for s in ["aopt", "aopt_comp", "greedy_ridge", "kmedoids", "pivqr"]:
            cells = []
            for k in (3, 10, 20):
                r = d.loc[(s, k)]
                x = f"{cnum(r.diff_mse)} {cci(r.lo, r.hi)}"
                if r.holm_reject:
                    x = f"\\textbf{{\\boldmath {cnum(r.diff_mse)}}} {cci(r.lo, r.hi)}"
                cells += [x, pval(r.p_holm)]
            t += SELN[s] + " & " + " & ".join(cells) + " \\\\\n"
    t += "\\bottomrule\n\\end{tabular}\n"
    write("tab_primary", t)


def tab_primary_methods():
    t = FOOT + "\\begin{tabular}{@{}ll" + "lr" * 3 + "@{}}\n\\toprule\n"
    t += " & & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{$k={k}$}}" for k in (3, 10, 20)) + " \\\\\n"
    t += "\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}\\cmidrule(lr){7-8}\n"
    t += "block & method & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ \\\\\n\\midrule\n"
    names = {"ridge": "ridge", "knn": "kNN", "trees": "trees"}
    for blk in "AE":
        d = read(f"e1_{blk}_primary_methods.csv").set_index(["method", "k"])
        for m in ["ridge", "knn", "trees"]:
            cells = []
            for k in (3, 10, 20):
                r = d.loc[(m, k)]
                v = cnum(r.fa_minus_method)
                if r.holm_reject:
                    v = f"\\textbf{{\\boldmath {v}}}"
                cells += [f"{v} {cci(r.lo, r.hi)}", pval(r.p_holm)]
            t += f"{blk} & {names[m]} & " + " & ".join(cells) + " \\\\\n"
        if blk == "A":
            t += "\\midrule\n"
    t += "\\bottomrule\n\\end{tabular}\n"
    write("tab_primary_methods", t)


def tab_primary_e3():
    t = "\\footnotesize\n\\begin{tabular}{@{}llllrr@{}}\n\\toprule\n"
    t += "setting & selector & versus & $\\Delta$MSE (95\\% CI) & $p_{\\mathrm{Holm}}$ & $n$ \\\\\n\\midrule\n"
    g = read("e3_group_primary.csv")
    gn = {"aopt_group": "group-aware A-opt", "greedy_ridge": "greedy-ridge", "kmedoids": "k-medoids"}
    vs = {"minus_random": "random", "minus_aopt_groupblind": "group-blind A-opt"}
    for grp in ["Classification", "Clustering", "Retrieval", "STS"]:
        for _, r in g[g.group == grp].iterrows():
            v = cnum(r["mean"])
            if r.holm_reject:
                v = f"\\textbf{{\\boldmath {v}}}"
            t += f"{grp}, $k=5$ & {gn[r.selector]} & {vs[r.comparison]} & {v} {cci(r.lo, r.hi)} & {pval(r.p_holm)} & {int(r.n)} \\\\\n"
    t += "\\midrule\n"
    for blk in "AE":
        c = read(f"e3_cost_{blk}_primary.csv")
        for _, r in c.iterrows():
            v = cnum(r["mean"])
            if r.holm_reject:
                v = f"\\textbf{{\\boldmath {v}}}"
            ref = "random" if r.ref == "random" else "cost-blind A-opt-comp"
            t += f"block {blk}, {int(r.budget)}\\,s & cost-aware A-opt-comp & {ref} & {v} {cci(r.lo, r.hi)} & {pval(r.p_holm)} & {int(r.n)} \\\\\n"
    t += "\\bottomrule\n\\end{tabular}\n"
    write("tab_primary_e3", t)


# ---------------------------------------------------------------- T3
def tab_llm():
    boards = [("oll", "Open LLM", [1, 2, 3]), ("helm", "HELM Lite", [1, 2, 3, 5]), ("livebench", "LiveBench", [1, 2])]
    mse = {"oll": read("e6_oll_mse.csv"), "helm": read("e6_helm_mse.csv"), "livebench": read("e6_livebench_mse.csv")}
    pr = read("e6_paired.csv")
    ncol = sum(len(k) for _, _, k in boards)
    t = FOOT + "\\begin{tabular}{@{}l" + "r" * ncol + "@{}}\n\\toprule\n"
    t += " & " + " & ".join(f"\\multicolumn{{{len(ks)}}}{{c}}{{{nm}}}" for _, nm, ks in boards) + " \\\\\n"
    pos = 2
    for _, _, ks in boards:
        t += f"\\cmidrule(lr){{{pos}-{pos + len(ks) - 1}}}"
        pos += len(ks)
    t += "\n$k$ & " + " & ".join(str(k) for _, _, ks in boards for k in ks) + " \\\\\n\\midrule\n"
    t += f"\\multicolumn{{{ncol + 1}}}{{@{{}}l}}{{\\textit{{selector (FA inference)}}}} \\\\\n"
    SEL = [("random", "random"), ("aopt_comp", "A-opt-comp"), ("kmedoids", "k-medoids"), ("best_subset", "best subset (brute force)")]
    for s, nm in SEL:
        cells = []
        for bd, _, ks in boards:
            m = mse[bd]; m = m[(m.selector == s) & (m.method == "fa")].iloc[0]
            for k in ks:
                v = num(m[str(k)])
                if s != "random":
                    q = pr[(pr.board == bd) & (pr.kind == "selector") & (pr.selector == s) & (pr.k == k)].iloc[0]
                    assert abs(q.mse_ref - m[str(k)]) < 1e-9
                    if q.p_holm < 0.05 and q["diff"] > 0:
                        v = f"\\textbf{{\\boldmath {v}}}"
                cells.append(v)
        t += nm + " & " + " & ".join(cells) + " \\\\\n"
    t += "\\midrule\n" + f"\\multicolumn{{{ncol + 1}}}{{@{{}}l}}{{\\textit{{inference on the A-opt-comp subset}}}} \\\\\n"
    for meth, nm in [("fa", "FA"), ("ridge", "ridge"), ("knn", "kNN"), ("trees", "trees")]:
        cells = []
        for bd, _, ks in boards:
            m = mse[bd]; m = m[(m.selector == "aopt_comp") & (m.method == meth)].iloc[0]
            for k in ks:
                v = num(m[str(k)])
                if meth != "fa":
                    q = pr[(pr.board == bd) & (pr.kind == "method") & (pr.selector == "aopt_comp") & (pr.other == meth) & (pr.k == k)].iloc[0]
                    assert abs(q.mse_other - m[str(k)]) < 1e-9
                    if q.p_holm < 0.05 and q["diff"] < 0:
                        v = f"\\textbf{{\\boldmath {v}}}"
                cells.append(v)
        t += nm + " & " + " & ".join(cells) + " \\\\\n"
    t += "\\bottomrule\n\\end{tabular}\n"
    write("tab_llm", t)


if __name__ == "__main__":
    tab_data(); tab_primary(); tab_primary_methods(); tab_primary_e3(); tab_llm()
