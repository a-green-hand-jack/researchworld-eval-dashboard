"""Fill the NeurIPS 2026 checklist template (tpl_dl/s26/checklist.tex) with the answers below -> paper/checklist_filled.tex"""
import re
t = open("/work/tpl_dl/s26/checklist.tex").read()
t = re.sub(r"%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%", "", t, flags=re.S)
A = [
 ("Yes", "Abstract and introduction state the scope (mean of the label, fixed inputs), the closed-form frontier, the Monte-Carlo evidence (design recorded in a committed file, with amendments), and the negative/conditional findings; the post hoc status of LS-PPI is stated."),
 ("Yes", "A dedicated Discussion and limitations section lists ten limitations (mean only, asymptotic frontier for regular estimators, pool-as-population protocol, constructed logit variants, post hoc elements, Monte-Carlo error, excluded input-changing methods, untuned hyper-parameters, planned-but-not-done items, post hoc changes), and Appendix B lists deviations from the recorded rules."),
 ("Yes", "Assumptions are stated in the Propositions; derivations are in Appendix A. Remarks marked heuristic (first-order price, kurtosis expression) are explicitly not theorems and are compared with simulations."),
 ("Yes", "Estimators, protocol, seeds, grids, hyper-parameters and decision rules are specified in Sections 4-5 and Appendix B; the design record DESIGN.md is part of the supplement."),
 ("Yes", "Code, design record, per-trial results (npz), summary tables and exact commands are in the supplementary archive (README_REPRO.md). The data are the public ppi-python v0.2.3 example data sets, downloaded by code/get_data.py."),
 ("Yes", "Sample sizes, number of trials, grids, basis/fold/GBM settings, how they were chosen (fixed in advance, not tuned) and which parts are post hoc are described in Sections 4-5 and Appendix B."),
 ("Yes", "Coverage with Wilson 95% intervals and width ratios with paired bootstrap 95% intervals over trials are reported; their source of randomness (Monte-Carlo trials from a fixed pool) is stated, and variation across data sets is reported only as counts of cells."),
 ("Yes", "Appendix E and the timing table give the compute environment (CPU only, 4-core cgroup quota), per-method time per trial and total wall time."),
 ("Yes", "The work uses public, non-personal benchmark data and simulations and raises no ethics concerns beyond those of standard statistical methodology."),
 ("NA", "Foundational statistical methodology; the paper makes no claim of societal impact. The Discussion cautions that all intervals can be invalid under shift and for small samples, which matters when they are used for scientific or policy decisions."),
 ("NA", "No models or data with a high risk of misuse are released."),
 ("Yes", "ppi-python (MIT) and its example data sets are cited; the data sets carry no separate licence statement in the repository (stated in README_REPRO.md), originals are cited via the package; no data are redistributed."),
 ("Yes", "The released code, design record and result files are documented in README_REPRO.md."),
 ("NA", "No crowdsourcing or human-subject experiments were conducted."),
 ("NA", "No human subjects; no IRB approval required."),
 ("Yes", "The research, code and manuscript were produced by an autonomous LLM agent (Claude Sonnet 5.5) operating without human intervention; this is declared in the paper (Reproducibility section). LLMs are not a component of the proposed method."),
]
it = iter(A)
def sub(m):
    a, j = next(it)
    return None
out, n = [], 0
parts = re.split(r"(\\item\[\] Answer: \\answerTODO\{\}[^\n]*\n\s*\\item\[\] Justification: \\justificationTODO\{\}[^\n]*\n)", t)
res = []
for p in parts:
    if p.startswith("\\item[] Answer:"):
        a, j = A[n]; n += 1
        macro = {"Yes": "\\answerYes{}", "No": "\\answerNo{}", "NA": "\\answerNA{}"}[a]
        j = j.replace("_", "\\_").replace("%", "\\%")
        res.append(f"\\item[] Answer: {macro}\n    \\item[] Justification: {j}\n")
    else:
        res.append(p)
assert n == len(A), n
open("/work/paper/checklist_filled.tex", "w").write("".join(res))
print("questions filled:", n)
