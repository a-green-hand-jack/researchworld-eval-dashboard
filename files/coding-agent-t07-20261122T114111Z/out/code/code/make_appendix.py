"""Writes paper/tests_summary.tex from results/tests.txt and paper/checklist_filled.tex from the template checklist."""
import re
T = open("/work/results/tests.txt").read().strip().splitlines()
esc = lambda x: x.replace("\\", "").replace("_", "\\_").replace("%", "\\%").replace("&", "\\&").replace("#", "\\#")
L = ["Output of \\texttt{code/tests.py} (run before the main grid; all assertions passed). [1] random-mean MAE vs finite-population normal-approximation theory (IFEval, all models as targets); [2] IRT recovery on synthetic $d{=}2$ data; [3] CV-IRT with a deliberately wrong predictor ($0.3\\times$ discriminations, difficulties shifted by $+1$): the IRT-only estimate is biased, the difference estimator is not (1500 draws; mean signed error over draws), the shrink estimate is only partly corrected; [4] Spearman/Kendall null; [5] selection invariants.",
     "\\begin{scriptsize}\\begin{verbatim}"]
L += [l for l in T]
L.append("\\end{verbatim}\\end{scriptsize}")
open("/work/paper/tests_summary.tex", "w").write("\n".join(L) + "\n")

ANS = {
 1: ("Yes", "Abstract and introduction state the protocols, the comparison and the limited, conditional nature of the findings (model pools fixed; shift proxied by accuracy rank)."),
 2: ("Yes", "Section 6 (Discussion and limitations) lists proxies for shift, model-pool composition, dependence of splits, tuning leakage, post-pilot design of the shrink estimator and re-implemented baselines."),
 3: ("NA", "No theorems. Section 3 gives standard survey-sampling facts for the difference estimator with a citation; the unbiasedness of the cross-fitted version is only tested empirically (Appendix A.2), and the noise-floor argument is an estimate."),
 4: ("Yes", "Sections 3--4 give the estimators, hyper-parameters, splits, metrics, seeds and aggregation; the repository README lists data version, environment and commands."),
 5: ("Yes", "Public data at a fixed commit; all code, seeds, commands, and the script-to-table/figure map are in the supplementary material."),
 6: ("Yes", "Section 4 and Appendix A describe splits, replicates, tuning on dev splits, optimiser (L-BFGS, 200 iterations) and fixed hyper-parameters."),
 7: ("Yes", "All headline results carry 95\\% two-level bootstrap intervals (benchmarks then splits), described in Section 4; they are conditional on the fixed model pools (stated), and no multiplicity correction is applied."),
 8: ("Yes", "CPU only, 4 usable cores; the main grid took the wall-clock time stated in Section 4; the README gives the times of the other runs. Exploratory pilots and a first dev-grid launch (killed because only 4 cores were available) were also run."),
 9: ("Yes", "The work uses public, anonymous model-by-item score matrices and involves no human subjects."),
 10: ("Yes", "Section 6 notes a possible harm (over-trusting cheap evaluations of frontier models) and that results caution against it; no direct negative applications are foreseen."),
 11: ("NA", "No models or scraped data are released."),
 12: ("Yes", "Data: benchmark-prediction repository (MIT; fixed commit), originating from the Open LLM Leaderboard and HELM; cited in Section 4. Libraries (numpy, scipy, scikit-learn, pandas, matplotlib) are listed with versions in the README."),
 13: ("Yes", "The code release is documented (README); no new datasets are released."),
 14: ("NA", "No crowdsourcing or human subjects."),
 15: ("NA", "No human subjects."),
 16: ("NA", "No LLM is used as a component of the method; LLM-based tooling was used for coding and writing assistance only."),
}
t = open("/work/tpl/nips/checklist.tex").read()
a = t.index("\\begin{enumerate}")
head = "\\section*{NeurIPS Paper Checklist}\n\n"
body = t[a:]
cnt = [0]
def rep(m):
    return m.group(0)
# replace answers in order
parts = re.split(r"(\\item\[\] Answer: \\answerTODO\{\}[^\n]*\n\s*\\item\[\] Justification: \\justificationTODO\{\})", body)
out = []
k = 0
for p in parts:
    if p.startswith("\\item[] Answer: \\answerTODO"):
        k += 1
        ans, just = ANS[k]
        out.append("\\item[] Answer: \\answer%s{}\n    \\item[] Justification: %s" % (ans, just))
    else:
        out.append(p)
assert k == 16, k
open("/work/paper/checklist_filled.tex", "w").write("\\newpage\n" + head + "".join(out))
print("appendix files written")
