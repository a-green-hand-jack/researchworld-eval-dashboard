"""Tab A7 (appendix, post hoc): history-size learning curve, the 1/M -> 0 extrapolation of the real error.

Reads results/learning_curve_fit.csv (real rows, E_meas, random selection, per-benchmark targets, family split): the history is
refit on M/4, M/2 and M rows (family-grouped); E(k) is regressed on 1/M-tilde (harmonic-mean column count) through the three
points. Columns: error with the full history E(M); the extrapolated intercept (linear, with its bootstrap interval; quadratic;
through the last two points); the same linear estimator applied to the matching simulation drawn from the fitted model, whose
true oracle error E_orc is also given; real minus simulated intercept with its interval. Three points per fit: post hoc.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
lc = common.load(a.results, "learning_curve_fit.csv")
prelim = common.require_final(a.results, ["learning_curve_fit.csv"], a.preliminary)
lc = lc[(lc.kind == "real") & (lc.quantity == "E_meas") & (lc.sel == "random") & (lc.metric == "per_bench")]
ML = {"block60": "MTEB block60", "helm_mmlu": "HELM-MMLU"}
f = lambda x: "--" if x != x else f"{x:.3f}".replace("-", "$-$")
ci = lambda v, lo, hi: f"{f(v)} [{f(lo)},{f(hi)}]"
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{llccccc}", r"\toprule",
     r"Matrix & $k$ & $E(M)$ & linear intercept & quad. & last two & real $-$ sim. \\", r"\midrule"]
rows = []
for n, m in enumerate(ML):
    d = lc[lc.matrix == m].sort_values("k")
    for i, r in enumerate(d.itertuples()):
        L.append(f"{ML[m] if i == 0 else ''} & {r.k} & {f(r.E_at_M)} & {ci(r.intercept, r.intercept_lo, r.intercept_hi)} & {f(r.intercept_quad)} & "
                 f"{f(r.intercept_last2)} & {ci(r.intercept_minus_sim_intercept, r.imsi_lo, r.imsi_hi)} \\\\")
        rows.append((m, r.k, r.E_at_M, r.intercept, r.intercept_quad, r.intercept_last2, r.sim_oracle_ref, r.sim_intercept_ref,
                     r.intercept_minus_sim_intercept, r.imsi_lo, r.imsi_hi))
    if n < len(ML) - 1:
        L.append(r"\addlinespace")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
os.makedirs(a.outdir, exist_ok=True)
open(os.path.join(a.outdir, "tab7_learning.tex"), "w").write(("% PRELIMINARY\n" if prelim else "") + "\n".join(L) + "\n")
sims = "; ".join(f"{ML[m]} k={k}: sim. oracle E_orc {o:.3f}, sim. intercept {si:.3f}" for m, k, _, _, _, _, o, si, *_ in rows)
open(os.path.join(a.outdir, "tab7_learning.md"), "w").write(
    "Tab A7 proposed caption (post hoc; three points per fit): history-size learning curve of the real error, family-held-out, PPCA, random "
    "selection, per-benchmark targets in squared z units. The history is refit on M/4, M/2 and M rows (family-grouped) and the error at k is extrapolated to "
    "1/M-tilde -> 0 (M-tilde: harmonic-mean column count) by a line through the three points (linear intercept, 95% family-bootstrap interval), a quadratic and the last two points. "
    "The linear line through three convex points is biased high: on the simulations drawn from the fitted model (where the true oracle error is known) the same estimator "
    "returns the oracle error to within 0.008, and the last column is the real intercept minus the matching simulation's intercept under the same estimator "
    "(sim8 for block60, sim2 for HELM-MMLU) with its interval. HELM-MMLU has 20 families and the extrapolations are unstable (quadratic intercept below zero). "
    f"Matching simulations: {sims}.\n")
common.provenance(a.results, a.outdir, "tab7_learning", ["learning_curve_fit.csv"])
