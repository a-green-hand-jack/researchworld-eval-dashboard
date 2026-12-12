"""Table A2 (appendix A): the Arrhythmia d-curve, d in {40, 100, 262}, XGBoost and LR (model seed 0, n = 30 instances, R = 10 reruns).

(a) share of instances whose top-3 set is reliable (r_3 >= 0.95) at the shipped budget: the shipped Kernel default, and the best of
Kernel / Kernel without l1 / Permutation / Cov.-Lee at 1x (dcurve.csv, kind = shipped / best_common; the best of the arms is a selection
and so optimistic).  (b) E5 on the same cells: p_cert = P(top-3 correct | certified) for the rules that stop on a certificate at
(k = 3, delta = .05), and the share of instances certified within the budget for K_maxt (e5_calibration.csv, mode = stop).
Intervals: 95% percentile bootstrap over instances, as in the result files.  Output: tables/tabA2_dcurve.tex (tabular, \\footnotesize).
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from data import read, need
import figstyle as fs

ARM = {"covK": "Cov.--Lee", "shapK": "Kernel, no $\\ell_1$", "shapP": "Permut.", "shapKdef": "Kernel"}
RULES = ["K_plugin", "K_split", "P_split", "K_maxt"]
HEAD = {"K_plugin": "$K_{\\mathrm{plug}}$", "K_split": "$K_{\\mathrm{split}}$", "P_split": "$P_{\\mathrm{split}}$", "K_maxt": "$K_{\\max t}$"}


def f(v):
    t = f"{v:.2f}"
    if t == "1.00":
        return "1"
    if t == "0.00":
        return "0"
    return t.replace("0.", ".", 1)


def ci(v, lo, hi):
    return f"{f(v)} \\scriptsize({f(lo)}--{f(hi)})"


def main(out):
    d = read("dcurve.csv")
    need(d, ["family", "d", "model", "cell", "arm", "budget", "n_inst", "R", "share", "lo", "hi", "kind", "k"], "dcurve")
    e = read("e5_calibration.csv")
    need(e, ["cell", "rule", "delta", "k", "mode", "stream", "p_cert", "p_cert_lo", "p_cert_hi", "cert_rate", "n_inst", "R"], "e5_calibration")
    d = d[(d.family == "arrhythmia") & (d.k == 3) & (d.model.isin(["lr", "gbdt"]))]
    e = e[(e.k == 3) & (e.delta == 0.05) & (e["mode"] == "stop")]
    cells = sorted(d.cell.unique(), key=lambda c: (int(d[d.cell == c].d.iloc[0]), d[d.cell == c].model.iloc[0] != "lr"))
    a, b = [], []
    for c in cells:
        x = d[d.cell == c]
        sh = x[x.kind == "shipped"].iloc[0]
        bc = x[(x.kind == "best_common") & (x.budget.astype(str) == "1")].iloc[0]
        ex = e[e.cell == c]
        assert (ex.n_inst == sh.n_inst).all() and (ex.R == sh.R).all(), c
        lab = f"{int(sh.d)} & {fs.MODEL_LABEL[sh.model]}"
        a.append(f"{lab} & {int(sh.n_inst)}/{int(sh.R)} & {ci(sh.share, sh.lo, sh.hi)} & {ARM[bc.arm]} & \\multicolumn{{2}}{{c}}{{{ci(bc.share, bc.lo, bc.hi)}}} \\\\")
        cells_b = []
        for r in RULES:
            q = ex[ex.rule == r]
            assert len(q) == 1, (c, r)
            q = q.iloc[0]
            cells_b.append("--" if np.isnan(q.p_cert) else ci(q.p_cert, q.p_cert_lo, q.p_cert_hi))
        q = ex[ex.rule == "K_maxt"].iloc[0]
        b.append(f"{lab} & " + " & ".join(cells_b) + f" & {f(q.cert_rate)} \\\\")
        if sh.model == "gbdt" and sh.d != 262:
            a.append("\\addlinespace")
            b.append("\\addlinespace")
    # one 7-column tabular, two panels, each with its own column header
    t = ["\\begin{tabular}{@{}rlccccc@{}}", "\\toprule",
         "\\multicolumn{7}{@{}l}{(a) share of instances reliable at $(k{=}3,\\,0.05)$, shipped budget} \\\\", "\\midrule",
         "$d$ & Model & $n/R$ & Shipped Kernel & Best arm at $1\\times$ & \\multicolumn{2}{c}{Its share} \\\\", "\\midrule"] + a + [
         "\\midrule", "\\multicolumn{7}{@{}l}{(b) $p_{\\mathrm{cert}}$: share of certified top-3 sets that are correct ($\\delta{=}.05$), and $K_{\\max t}$ certified share} \\\\", "\\midrule",
         "$d$ & Model & " + " & ".join(HEAD[r] for r in RULES) + " & cert.\\ share \\\\", "\\midrule"] + b + ["\\bottomrule", "\\end{tabular}"]
    with open(out, "w") as fh:
        fh.write("\\footnotesize\\setlength{\\tabcolsep}{3.5pt}\n" + "\n".join(t) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tabA2_dcurve.tex")
