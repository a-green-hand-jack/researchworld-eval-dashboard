"""Table 2 (claim H5: do data-computable diagnostics predict error out of sample, and do they tell you when the sandwich interval
can be trusted?). LaTeX tabular written from experiment-repo results; no number is typed.

Block A, setting level (`results/summary/h5_setting_level.csv`, `h5_increments.csv`): linear / logistic models fitted on the
training settings (dc-sbm, ba graphs) and scored on held-out settings (Watts-Strogatz graphs) and on the two real graphs.
R^2 is of log RMSE; AUC is for |bias| > 0.10; the gain column is the increase in held-out R^2 over the model in the first row (superscript a) or the second row (b), with a 95%
bootstrap interval over test settings (the training fit is not refit in the bootstrap).
Block B, replication level: coverage of the nominal 95% HC1 interval among replications that a flag marks unsafe / safe, with a 95%
interval that treats settings as the sampling unit (ratio-estimator SE over settings; replications within a setting are correlated).
The flags and the row filter are those of experiment-repo `analyze.py`; the script asserts that its pooled coverages equal
`results/summary/h5_conditional_coverage.csv`.
Usage: python3 -I figtab/tab2_diagnostics.py RESULTS_RAW_ROOT OUT.tex
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import load, style

NAMES = {"A_trivial": r"$(n,\bar d,p)$", "B_+sandwich": r"+ sandwich SE", "C_+gap,lev": r"+ gap, leverage, cond.",
         "D_+extrap-check": r"+ extrapolation checks"}
GAIN_FROM = {"B_+sandwich": "A_trivial", "C_+gap,lev": "B_+sandwich", "D_+extrap-check": "B_+sandwich"}
SPLITS = [("heldout_ws", "held-out graphs"), ("real", "real graphs")]
FLAGS = [("curv_test(|t|>2)", "curvature test, $|t|>2$"), ("extrap_val(|t|>2)", "extrap. validation, $|t|>2$"),
         ("delta_quad(|z|>2)", "quadratic-term test, $|z|>2$"), ("support(gap_dist>0.1)", "support gap $>0.1$"),
         ("any_check(curv|ev|dq)", "any of the three tests")]

def cluster_prop(g):
    """Share and its SE with settings (cell) as the sampling unit."""
    c = g.groupby("cell")["cov"].agg(["sum", "count"])
    m = c["count"].sum(); p = c["sum"].sum() / m
    k = len(c)
    se = np.sqrt(k / (k - 1) * ((c["sum"] - p * c["count"]) ** 2).sum()) / m if k > 1 else np.nan
    return p, se, int(m), k

def pm(p, se):
    return f"{100 * p:.0f}$\\pm${100 * 1.96 * se:.0f}"

def main(root, out):
    summ = os.path.join(root, "..", "summary")
    sl = pd.read_csv(os.path.join(summ, "h5_setting_level.csv")); inc = pd.read_csv(os.path.join(summ, "h5_increments.csv"))
    sl = sl[sl.thr == 0.1]
    d = load.t2_replications(root)
    ref = pd.read_csv(os.path.join(summ, "h5_conditional_coverage.csv"))
    ncol = 1 + 3 * len(SPLITS)
    L = [r"\begin{tabular}{@{}l" + "ccc" * len(SPLITS) + r"@{}}", r"\toprule",
         " & " + " & ".join(r"\multicolumn{3}{c}{" + nm + "}" for _, nm in SPLITS) + r" \\",
         r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
         r"\textbf{A.} Setting model & $R^2$ & AUC & gain & $R^2$ & AUC & gain \\", r"\midrule"]
    for f, nm in NAMES.items():
        row = [nm]
        for sp, _ in SPLITS:
            r = sl[(sl.test == sp) & (sl.features == f)].iloc[0]
            row += [f"{r.heldout_R2_logRMSE:.2f}".replace("-", "$-$"), f"{r.AUC_bias_gt_thr:.2f}"]
            if f in GAIN_FROM:
                i = inc[(inc.test == sp) & (inc.from_ == GAIN_FROM[f]) & (inc.to == f)].iloc[0]
                row.append(f"{i.dR2:.2f} [{i.lo:.2f},{i.hi:.2f}]" + (r"$^{a}$" if GAIN_FROM[f] == "A_trivial" else r"$^{b}$"))
            else:
                row.append("--")
        L.append(" & ".join(row) + r" \\")
    n_te = {sp: int(sl[sl.test == sp].n_test.iloc[0]) for sp, _ in SPLITS}
    L += [r"\midrule",
          r"\textbf{B.} Flag & \% flagged & unsafe & safe & \% flagged & unsafe & safe \\", r"\midrule"]
    for fl, nm in FLAGS:
        mask = {"curv_test(|t|>2)": d.abs_curv_t > 2, "extrap_val(|t|>2)": d.abs_ev_t > 2, "delta_quad(|z|>2)": d.abs_dq_z > 2,
                "support(gap_dist>0.1)": d.gap_dist > 0.1}
        mask["any_check(curv|ev|dq)"] = mask["curv_test(|t|>2)"] | mask["extrap_val(|t|>2)"] | mask["delta_quad(|z|>2)"]
        row = [nm]
        for sp, _ in SPLITS:
            m = (d.split == sp)
            un, sa = d[m & mask[fl]], d[m & ~mask[fl]]
            row.append(f"{100 * len(un) / m.sum():.0f}")
            for g, lab in ((un, "flagged_unsafe"), (sa, "flagged_safe")):
                p, se, nrep, k = cluster_prop(g)
                r = ref[(ref.flag == fl) & (ref.split == sp) & (ref.group == lab)].iloc[0]
                assert abs(p - r.cov_hc) < 1e-9 and nrep == r.n_rep, (fl, sp, lab, p, r.cov_hc)
                row.append(pm(p, se))
        L.append(" & ".join(row) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    L = style.tex_wrap(L)
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    print(load.dropped_note(root, "t2"))
    print(f"t2 settings: held-out {n_te['heldout_ws']}, real {n_te['real']}; training {d[d.split=='train'].cell.nunique()}; "
          f"replications used {len(d)}; threshold |bias|>0.10")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
