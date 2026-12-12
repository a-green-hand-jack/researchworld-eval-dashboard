"""Table 1: verdict per cell (the verdict map in numbers).

Usage: python3 tab1_verdicts.py RESULTS_DIR OUTPUT.tex [main|full]
Inputs (experiment-repo `results/`): cell_summary.csv, cell_summary_by_stratum.csv, cell_curves.csv, floor_summary.csv (optional).
Writes the tabular only (booktabs, no vertical rules); the report places the table and writes the title above it.
Entry = adequate fraction, a verdict letter (S sufficient: CI lower bound >= .90; U unreliable: CI upper bound < .50;
D depends: CI inside (.50, .90); B borderline: CI straddles a line), and in `full` the 95% CI.
main: protocol F; at the common budget (m = 128 coalitions; Arrhythmia m = 256) random and boundary stratum for shap_default and
shap_l1off; global-ranking null; at the library default B the pooled shap_default fraction against phi* and against phi_lim;
B for 90% (shap_default, pooled, F), `>` when the grid never reaches it;
protocol R (background redrawn per run) pooled at the library-default B for both explainers, n/r where protocol R was not run.
full: every cell, F and R, pooled / random / boundary, at the common budget and at the library default, with CIs.
A cell absent from the files, or incomplete, prints --; nothing is filled.
"""
import os, sys
import numpy as np
import pandas as pd
import style

res, out = sys.argv[1], sys.argv[2]
mode = sys.argv[3] if len(sys.argv) > 3 else "main"
COMMON_M = {"arrhythmia": 256}
COMMON_DEFAULT = 128
L = {"sufficient": "S", "depends": "D", "unreliable": "U", "borderline": "B"}


def read(name):
    p = os.path.join(res, name)
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()


cs, st, cv = read("cell_summary.csv"), read("cell_summary_by_stratum.csv"), read("cell_curves.csv")
cs = cs[cs.complete == 1]
KEYS = ["dataset", "model", "explainer", "protocol"]
# the stratum and curve files list partial cells too: keep only the cells complete in cell_summary
done = cs[KEYS].drop_duplicates()
st = st.merge(done, on=KEYS) if len(st) else st
cv = cv.merge(done, on=KEYS) if len(cv) else cv


def pick(df, ds, md, ex, pr, m=None, default=False, stratum=None):
    q = df[(df.dataset == ds) & (df.model == md) & (df.explainer == ex) & (df.protocol == pr)]
    if stratum is not None and "stratum" in q:
        q = q[q.stratum == stratum]
    q = q[q.is_default == 1] if default else q[q.m == (m if m is not None else COMMON_M.get(ds, COMMON_DEFAULT))]
    return q.iloc[0] if len(q) else None


def f2(x):
    s = f"{x:.2f}"
    return s[1:] if s.startswith("0.") else s


def entry(r, ci=False, pre="", sfx=""):
    if r is None or pd.isna(r.get(pre + "frac_adequate" + sfx, np.nan)):
        return "--"
    v = r[pre + "verdict" + sfx] if (pre + "verdict" + sfx) in r.index else ""
    s = f2(r[pre + "frac_adequate" + sfx]) + (f" {L.get(v, '')}" if isinstance(v, str) else "")
    if ci:
        s += f" [{f2(r[pre + 'ci_lo' + sfx])}, {f2(r[pre + 'ci_hi' + sfx])}]"
    return s


def kb(x):
    return f"{x / 1000:.1f}"


cells = sorted({(r.dataset, r.model) for r in cs.itertuples()},
               key=lambda k: (list(style.LEVEL_LABEL).index(k[0]), list(style.MODEL_LABEL).index(k[1])))
lines = []
if mode == "main":
    lines += [r"{\setlength{\tabcolsep}{2.4pt}\begin{tabular}{@{}ll c cc cc cc c cc@{}}", r"\toprule",
              r" & & & \multicolumn{4}{c}{common $B$} & \multicolumn{2}{c}{own $B$, default} & & \multicolumn{2}{c}{R, own $B$} \\",
              r"\cmidrule(lr){4-7}\cmidrule(lr){8-9}\cmidrule(lr){11-12}",
              r" & & & \multicolumn{2}{c}{default} & \multicolumn{2}{c}{l1off} & & & & default & l1off \\",
              r"\cmidrule(lr){4-5}\cmidrule(lr){6-7}",
              r"Data & Model & null & rand. & bound. & rand. & bound. & vs $\phi^\ast$ & vs $\phi_{\lim}$ & $B_{90}$ (k) & & \\", r"\midrule"]
    prev = prev_shown = None
    for ds, md in cells:
        if prev is not None and ds != prev:
            lines.append(r"\addlinespace")
        prev = ds
        row = [style.SHORT_LABEL[ds] if ds != prev_shown else "", style.MODEL_LABEL[md]]
        prev_shown = ds
        r0 = pick(cs, ds, md, "shap_default", "F")
        row.append(f2(r0.null_global_frac_adequate) if r0 is not None and pd.notna(r0.get("null_global_frac_adequate", np.nan)) else "--")
        for ex in ("shap_default", "shap_l1off"):
            for sname in ("random", "boundary"):
                row.append(entry(pick(st, ds, md, ex, "F", stratum=sname)) if len(st) else "--")
        d0 = pick(cs, ds, md, "shap_default", "F", default=True)
        if d0 is None:
            row += ["--", "--"]
        elif d0.exact_by_construction == 1:
            row += ["exact", "n/a"]
        else:
            row += [entry(d0), entry(d0, pre="lim_")]
        c = cv[(cv.dataset == ds) & (cv.model == md) & (cv.explainer == "shap_default") & (cv.protocol == "F")] if len(cv) else cv
        if len(c):
            c = c.iloc[0]
            if c.B_for_90pct_censored == 1:
                row.append("$>$" + kb(cs[(cs.dataset == ds) & (cs.model == md) & (cs.explainer == "shap_default") & (cs.protocol == "F")].rows_B.max()))
            else:
                row.append(kb(c.B_for_90pct))
        else:
            row.append("--")
        for ex in ("shap_default", "shap_l1off"):   # protocol R exists at attribute level only: "n/r" = not run
            rr = pick(cs, ds, md, ex, "R", default=True)
            row.append(entry(rr) if rr is not None else "n/r")
        lines.append(" & ".join(row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
else:
    lines += [r"\begin{longtable}{@{}lllllll@{}}", r"\toprule",
              r"Data & Model & Explainer & Prot. & Stratum & common $B$ & default $B$ \\", r"\midrule", r"\endhead"]
    last_ds = None
    for ds, md in cells:
        for ex in ("shap_default", "shap_l1off"):
            for pr in ("F", "R"):
                for sname, df_ in (("pooled", cs), ("random", st), ("boundary", st)):
                    kw = dict(stratum=sname) if sname != "pooled" else {}
                    if sname != "pooled" and not len(st):
                        continue
                    a, b = pick(df_, ds, md, ex, pr, **kw), pick(df_, ds, md, ex, pr, default=True, **kw)
                    if a is None and b is None:
                        continue
                    first = (sname == "pooled" and pr == "F")   # print the names once per block, not on every row
                    lines.append(" & ".join([style.SHORT_LABEL[ds] if first and ex == "shap_default" and ds != last_ds else "",
                                             style.MODEL_LABEL[md] if first and ex == "shap_default" else "",
                                             r"\texttt{%s}" % ex.replace("_", r"\_") if first else "", pr if sname == "pooled" else "", sname,
                                             entry(a, ci=True), entry(b, ci=True)]) + r" \\")
                    if first and ex == "shap_default":
                        last_ds = ds
            lines.append(r"\addlinespace[1pt]")
    lines += [r"\bottomrule", r"\end{longtable}"]
open(out, "w").write("\n".join(lines).replace("\\texttt{shap\\_default}", r"\texttt{shap\_default}") + "\n")
