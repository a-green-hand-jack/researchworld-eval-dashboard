"""Appendix table: sweeps of the tie level tau and of the agreement threshold, A_K at its default budget, d >= 12.

Reads cell_summary (analysis): arm A_K, default budget, the eight d >= 12 cells; top-1 (measure top1_agree, k = 1) and
top-3 Jaccard (jaccard_k, k = 3), strata non_tied@tau. For every (conclusion, tau, threshold) the cells are counted
as pass / inconclusive / fail by the rule of the paper (lower / upper end of the 95% interval of the pass share
against 0.90, from ci_lo / ci_hi). The non-tied share is n_stratum / n_instances per cell; a cell with no non-tied
instance has no row, so the cell count is shown. Formatting and counting only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

CONCL = [("top-1 equal", "top1_agree", 1, [0.80, 0.90, 0.95, 0.99]),
         ("top-3 Jaccard", "jaccard_k", 3, [0.60, 0.70, 0.80, 0.90])]
TAUS = ["0.01", "0.02", "0.05", "0.10"]
PRIMARY = {("top1_agree", 0.95), ("jaccard_k", 0.8)}


def state(lo, hi, bar=style.PASS_BAR):
    return "pass" if lo >= bar else ("fail" if hi < bar else "inc")


def pct(v):
    return f"{100 * v:.0f}" if v >= 0.01 else f"{100 * v:.1f}"


def main(results_dir, out):
    cs, src = io.load(results_dir, "cell_summary")
    cs = cs[(cs.arm == "A_K") & cs.is_default_budget & (cs.d >= 12)]
    ncell = cs.groupby(["dataset", "model"]).ngroups
    lines = [r"{\setlength{\tabcolsep}{4pt}\begin{tabular}{@{}lccrrrr@{}}", r"\toprule",
             r"$\tau$ & cells & non-tied share & \multicolumn{4}{c}{cells passing / inconclusive / failing at threshold} \\",
             r"\cmidrule(lr){4-7}"]
    for name, meas, k, thrs in CONCL:
        lines.append(r"\midrule")
        lines.append(rf"\multicolumn{{3}}{{@{{}}l}}{{\textit{{{name}}}}} & " + " & ".join(f"{t:.2f}" for t in thrs) + r" \\")
        for tau in TAUS:
            g = cs[(cs.measure == meas) & (cs.k == k) & (cs.stratum == f"non_tied@{tau}")]
            cells = g[g.threshold == thrs[0]]
            share = cells.n_stratum / cells.n_instances
            counts = []
            for t in thrs:
                s = [state(r.ci_lo, r.ci_hi) for r in g[g.threshold == t].itertuples()]
                c = f"{s.count('pass')} / {s.count('inc')} / {s.count('fail')}"
                counts.append(rf"\textbf{{{c}}}" if (meas, t) in PRIMARY and tau == "0.05" else c)
            rng = f"{pct(share.min())}--{pct(share.max())}\\%" if len(cells) else "--"
            lines.append(f"{tau} & {len(cells)} of {ncell} & {rng} & " + " & ".join(counts) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableC <- {src}; A_K default, {ncell} d>=12 cells; test from ci_lo/ci_hi vs {style.PASS_BAR}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
