"""Appendix table: the shipped Kernel SHAP at 2d and 4d coalitions, against the exact TreeSHAP reference.

Reads lib_2d (analysis): shap's KernelExplainer at nsamples = 2d and 4d on three cells (German GBDT, German RF,
ACSPublicCoverage GBDT; 100 instances x 5 runs), with three variants: the library default (l1_reg = num_features(10)),
the same sampler with l1_reg = 0, and the paired arm B (rank-aware solve). Columns: coalitions the library actually
evaluated per run, runs with max |phi| above 3x and 10x the exact max |phi| (share; the 10x share with its interval as delivered, cluster bootstrap over instances), median
relative L2 error to the exact attribution, and the share of runs whose top-1 equals the exact top-1 (interval as
delivered). Non-finite runs: none in any row (checked; column omitted). Formatting only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

VARIANT = {"A_K": "default", "A_kernel_l1off": "$\\ell_1$ off", "B": "B"}

def main(results_dir, out):
    lb, src = io.load(results_dir, "lib_2d")
    if (lb.nonfinite > 0).any():
        raise SystemExit("lib_2d has non-finite runs: the table omits that column; add it")
    lines = [r"{\setlength{\tabcolsep}{2.4pt}\begin{tabular}{@{}lllrrccc@{}}", r"\toprule",
             r"Cell ($d$) & Budget & Arm & coal. & med.\ rel.\ $L_2$ & \multicolumn{2}{c}{\% runs with $\max|\phi|$ above} & top-1 \\", r"\cmidrule(lr){6-7}",
             r" & & & & & $3\times$ exact & $10\times$ exact & = exact \\", r"\midrule"]
    prev = None
    for (ds, m, mult), g in lb.groupby(["dataset", "model", "budget_mult"], sort=False):
        if prev is not None and (ds, m) != prev:
            lines.append(r"\midrule")
        prev = (ds, m)
        for arm in ("A_K", "A_kernel_l1off", "B"):
            r = g[g.arm == arm].iloc[0]
            lines.append(f"{style.SHORT.get(ds, ds)} {m} ({int(r.d)}) & {int(mult)}$d$ & {VARIANT[arm]} & {r.coalitions_per_run:.0f} & "
                         f"{r.median_rel_l2:.2f} & {100 * r.maxphi_gt_3x:.1f} & "
                         f"{100 * r.maxphi_gt_10x:.1f} [{100 * r.maxphi_gt_10x_lo:.1f}, {100 * r.maxphi_gt_10x_hi:.1f}] & "
                         f"{r.top1_equals_exact:.2f} [{r.top1_equals_exact_lo:.2f}, {r.top1_equals_exact_hi:.2f}] \\\\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableH <- {src}; rows={len(lb)}; shap KernelExplainer at 2d/4d on 3 cells, 100 instances x 5 runs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
