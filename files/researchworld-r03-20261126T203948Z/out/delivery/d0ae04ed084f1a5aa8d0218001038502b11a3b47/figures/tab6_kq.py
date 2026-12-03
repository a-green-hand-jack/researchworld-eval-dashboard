"""Tab 6 (main, post hoc): history-only floor-free k_q, k_q = smallest k with Ehat(k) <= (1-q) Ehat(0).

Reads results/kcv_real_kq.csv (point k, 95% family-bootstrap interval lo/hi, share of resamples without a crossing; empty hi = open
above, empty k = the point estimate is not reached on the grid) and results/kcv_sim_coverage.csv (rows tau = cfg = all: coverage of the
true k_q in simulations with known truth, share of runs whose upper end is open). Cell: `k [lo,hi]`; `open` = the upper end is open
(more than 2.5% of resamples never cross, counted as +inf); `n.r.` = the point is not reached.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
prelim = common.require_final(a.results, ["kcv_real_kq.csv", "kcv_sim_coverage.csv"], a.preliminary)
kq = common.load(a.results, "kcv_real_kq.csv")
cov = common.load(a.results, "kcv_sim_coverage.csv")
cov = cov[(cov.tau == "all") & (cov.cfg == "all")].set_index("q")
ROWS = [("block60", "MTEB block60"), ("block40", "MTEB block40"), ("eng_v2", "MTEB eng\\_v2"), ("helm_mmlu", "HELM-MMLU subjects"),
        ("lite28", "HELM Lite"), ("olb2", "Open LLM Leaderboard v2"), ("olb12", "Open LLM Leaderboard v1+v2 overlap"), ("olb1", "Open LLM Leaderboard v1")]
QS = [0.5, 0.6, 0.7, 0.8]
f = lambda x: "n.r." if not np.isfinite(x) else f"{x:.0f}"


def cell(r):
    hi = "open" if not np.isfinite(r.hi) else f"{r.hi:.0f}"
    return f"{f(r.k)} [{f(r.lo)},{hi}]"


L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{4pt}", r"\begin{tabular}{lllll}", r"\toprule",
     r"Matrix & " + " & ".join(rf"$q={q:g}$" for q in QS) + r" \\", r"\midrule"]
for i, (m, lab) in enumerate(ROWS):
    d = kq[kq.matrix == m].set_index("q")
    L.append(f"{lab} & " + " & ".join(cell(d.loc[q]) for q in QS) + r" \\")
    if m in ("eng_v2", "lite28"):
        L.append(r"\addlinespace")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
os.makedirs(a.outdir, exist_ok=True)
open(os.path.join(a.outdir, "tab6_kq.tex"), "w").write(("% PRELIMINARY\n" if prelim else "") + "\n".join(L) + "\n")
cv = " / ".join(f"{100 * cov.loc[q].coverage:.1f}".rstrip("0").rstrip(".") for q in QS)
op = " / ".join(f"{100 * cov.loc[q].open_upper:.0f}" for q in QS)
nrun = int(cov.loc[0.5].runs)
nopen = {m: [int(not np.isfinite(r.hi)) for r in kq[kq.matrix == m].sort_values("q").itertuples()] for m, _ in ROWS}
nr_pt = [(m, q) for m, _ in ROWS for q in QS if not np.isfinite(kq[(kq.matrix == m) & (kq.q == q)].k.iloc[0])]
md = ("Tab 6 (post hoc; sources `kcv_real_kq.csv`, `kcv_sim_coverage.csv`) proposed caption: History-only, floor-free number of benchmarks to run, k_q: the smallest k with Ehat(k) <= (1-q) Ehat(0), "
      "where Ehat(0) is the error of the column-mean prediction and Ehat(k) is estimated from the history alone by family-grouped inner cross-validation (tuned PPCA, isotonic fit in k); no floor is used. "
      "Cell: point estimate [95% family-bootstrap interval]; a resample without a crossing counts as k = +inf, so `open` = the upper end of the interval is open (more than 2.5% of resamples never reach the target), "
      "`n.r.` = the point estimate itself is not reached on the grid. "
      f"On {nrun} simulated runs with known truth (6 spectra x family shift 0 and 0.5 x 25 repetitions) the interval contains the true new-family k_q in {cv}% for q = 0.5 / 0.6 / 0.7 / 0.8 (`kcv_sim_coverage.csv`), "
      f"with the upper end open in {op}% of the runs: the coverage is bought with width, and only q <= 0.6 is pinned down. "
      f"Cells with an open upper end: {sum(sum(v) for v in nopen.values())} of {len(ROWS) * len(QS)}; point not reached: {len(nr_pt)} ({', '.join(f'{m} q={q:g}' for m, q in nr_pt)}). "
      "Open LLM Leaderboard v1 reaches every q at k = 1 or 2: 57 of its 62 columns are MMLU subtasks, and experiment-repo attributes this to one general factor carrying most of the variance (results README), not tested here.\n")
open(os.path.join(a.outdir, "tab6_kq.md"), "w").write(md)
common.provenance(a.results, a.outdir, "tab6_kq", ["kcv_real_kq.csv", "kcv_sim_coverage.csv"])
