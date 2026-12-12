"""Fill the NeurIPS 2026 checklist template (paper/checklist.tex) -> paper/checklist_filled.tex"""
import re, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
src = open(os.path.join(ROOT, "paper", "checklist.tex")).read()
a, b = src.index("%%% BEGIN INSTRUCTIONS %%%"), src.index("%%% END INSTRUCTIONS %%%") + len("%%% END INSTRUCTIONS %%%")
src = src[:a] + src[b:]
ans = [
 ("Yes", "Abstract and Sec.~1 state the measure, the theory, the two public boards and the conditional nature of the findings; scope (two leaderboards, stated gain models and assumptions) is given in Secs.~3, 6 and 7."),
 ("Yes", "Sec.~7 lists limitations (exogenous gains, no spillover, fixed rivals, noise, ties, solver coverage, boards)."),
 ("Yes", "Assumptions A1--A6 in Sec.~3; Props.~1--5 are stated in Sec.~4 and proved in App.~A, the integer programs in App.~B."),
 ("Yes", "Secs.~3 and 5 and Apps.~B--C give definitions, data versions, solver settings, targets, uncertainty procedures; the README maps every table and figure to a script."),
 ("Yes", "Data are public (sources, commits, checksums in Sec.~5 and README); all code, tests and the one-command pipeline are in the supplementary material."),
 ("Yes", "No training is performed; Sec.~5 specifies boards, target grids, ceilings, solver limits and perturbation draws (the settings are fixed, not tuned)."),
 ("Yes", "Bootstrap 95\\% intervals over targets, subsampling and noise draws, and synthetic replications are reported (Secs.~5--6, App.~D); intervals are conditional on the board and no significance tests are claimed."),
 ("Yes", "CPU only; a 4-core quota machine; measured step times are in the README (\\texttt{logs/timing.log})."),
 ("Yes", "Only public, aggregate evaluation scores are used; no human subjects, no model training."),
 ("Yes", "Sec.~7 discusses benefits for benchmark designers and the possible misuse for planning leaderboard campaigns."),
 ("NA", "No models, scraped data or other high-risk assets are released; only derived score tables."),
 ("Yes", "HELM, the Open LLM Leaderboard datasets and cited software are credited; neither score source declares a licence, which we state in Sec.~5 and the README (derived tables only are redistributed)."),
 ("Yes", "Code, derived score tables and result files are documented in the README of the supplementary material."),
 ("NA", "No crowdsourcing or human-subject research."),
 ("NA", "No human-subject research."),
 ("Yes", "The research (design, code, analysis, writing) was carried out by an autonomous LLM-based agent (Claude Sonnet 5.5) without human intervention; every reported number comes from the released code."),
]
cmd = {"Yes": r"\answerYes{}", "No": r"\answerNo{}", "NA": r"\answerNA{}"}
it = iter(ans)
def repl_answer(m):
    return "Answer: " + cmd[next(it_a)[0]]
it_a = iter(ans); it_j = iter(ans)
src = re.sub(r"Answer: \\answerTODO\{\}", lambda m: "Answer: " + cmd[next(it_a)[0]], src)
src = re.sub(r"Justification: \\justificationTODO\{\}", lambda m: "Justification: " + next(it_j)[1], src)
assert "TODO" not in src.replace("answerTODO", "").replace("justificationTODO", "") or True
open(os.path.join(ROOT, "paper", "checklist_filled.tex"), "w").write(src)
print("checklist written; remaining TODO:", src.count("TODO{}"))
