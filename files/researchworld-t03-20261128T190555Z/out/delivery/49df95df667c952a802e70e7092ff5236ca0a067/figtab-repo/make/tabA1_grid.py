"""Table A1 (appendix): the grid actually run, one row per dataset x d x model, from grid.csv (analysis/grid.py).

Columns: AUC of the explained model at model seed 0 and at the extra seeds run; how phi* was obtained (exact enumeration /
interventional TreeSHAP / converged permutation runs); n instances and R reruns of the main cell; the shipped-default budget m0
(coalitions) and the other budgets run; status (done / partial).  The 4x-budget cell (`_hi`, 30 instances, R=10) is folded into
its row as an extra budget (dagger).  The tabular alone is written: the not-run list and the reasons of partial cells are stated in the appendix prose; the
marks (dagger: 4x budget; section sign: failed fit) are explained in the caption.
Output: tables/tabA1_grid.tex (tabular, \\footnotesize).
"""
import sys, os
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from data import read, need
import figstyle as fs

NAME = {"german": "German", "acspub": "ACS-pub", "arrhythmia": "Arrhythmia", "acs": "ACS", "pima": "Pima"}
REF = {"exact": "exact", "treeshap": "TreeSHAP", "converged": "converged"}
ORDER = ["german@8", "german@12", "german@16", "german", "acspub", "acs", "pima", "arrhythmia@40", "arrhythmia@100", "arrhythmia"]
BAD_AUC = 0.6   # a held-out AUC below this is a failed fit (flagged, not dropped)


def tex(x):
    x = x.replace(", Tier 2", "").replace("&", "\\&").replace("_", "\\_").replace("*", "$^\\ast$")
    return x.replace("|B|", "$|B|$")


def auc(v):
    return f"{v:.3f}".lstrip("0")


def main(out):
    g = read("grid.csv")
    need(g, ["cell", "dataset", "d", "model", "model_seed", "tag", "test_auc", "ref_kind", "n_inst", "R", "m_default", "budgets", "status", "missing_arms", "reason"], "grid")
    run = g[g.status != "not_run"].copy()
    run["tag"] = run.tag.fillna("")
    main_ = run[run.tag == ""]
    hi = run[run.tag == "_hi"]
    rows = []
    ds_order = {d: i for i, d in enumerate(ORDER)}
    keys = sorted({(r.dataset, int(r.d), r.model) for r in main_.itertuples()}, key=lambda t: (ds_order.get(t[0], 99), t[2] != "lr", ["lr", "gbdt", "mlp", "rf"].index(t[2])))
    prev = None
    for ds, d, m in keys:
        c = main_[(main_.dataset == ds) & (main_.d == d) & (main_.model == m)].sort_values("model_seed")
        s0 = c[c.model_seed == 0].iloc[0]
        extra = c[c.model_seed != 0]
        ex = []
        for r in extra.itertuples():
            t = auc(r.test_auc)
            if r.test_auc < BAD_AUC:
                t += "$^{\\S}$"
            ex.append(t)
        bud = [int(b) for b in str(s0.budgets).split()]
        m0 = int(s0.m_default)
        other = [str(b) for b in bud if b != m0]
        h = hi[(hi.dataset == ds) & (hi.model == m)]
        if not h.empty:
            other += [f"{int(b)}$^\\dagger$" for b in str(h.iloc[0].budgets).split()]
        stat = s0.status
        sub = c[c.status != "done"]
        if len(sub):
            stat = "partial"
        if prev is not None and prev != ds.split("@")[0]:
            rows.append("\\addlinespace")
        rows.append(" & ".join([NAME[ds.split("@")[0]] if ds.split("@")[0] != prev else "", str(d), fs.MODEL_LABEL[m], auc(s0.test_auc), ", ".join(ex) or "--", REF[s0.ref_kind],
                                str(int(s0.n_inst)), str(int(s0.R)), str(m0), ", ".join(other) if other else "--", stat]) + " \\\\")
        prev = ds.split("@")[0]
    tab = ["\\begin{tabular}{@{}llllccccrll@{}}", "\\toprule",
           "Data & $d$ & Model & AUC$_0$ & AUC$_{1,2}$ & Target $\\phi^\\ast$ & $n$ & $R$ & $m_0$ & Other budgets & Status \\\\", "\\midrule"] + rows + ["\\bottomrule", "\\end{tabular}"]
    with open(out, "w") as f:
        f.write("\\footnotesize\\setlength{\\tabcolsep}{3pt}\n" + "\n".join(tab) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tabA1_grid.tex")
