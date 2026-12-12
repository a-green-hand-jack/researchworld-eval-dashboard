"""Create paper/checklist_body.tex from the official NeurIPS 2026 checklist.tex by filling answers (instruction block removed)."""
import re
src = open("/work/paper/checklist.tex").read()
src = re.sub(r"%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%", "", src, flags=re.S)
A = [
 ("Yes", "Abstract and introduction state the questions, the grid and the findings, including where pre-registered predictions failed (Table~\\ref{tab:score}) and the conditions under which conclusions hold (Sec.~6)."),
 ("Yes", "Section 6 lists limitations (single split, marginal value function, model families, instance sample, capped Arrhythmia budget, convention-dependent threshold, post hoc analyses)."),
 ("NA", "The paper has no theoretical results; it is an empirical study."),
 ("Yes", "Sections 3--4 and Appendix A give datasets, models, hyper-parameters, explainers, budgets, seeds, statistics; the code archive reproduces every table and figure."),
 ("Yes", "All data are public (sources and versions in Appendix A); the supplementary code archive contains scripts and a README with environment, commands and expected run time."),
 ("Yes", "Sections 3--4 and Appendix A: splits, fixed (untuned) hyper-parameters, background and instance selection, explainer settings, repetitions."),
 ("Yes", "95\\% percentile-bootstrap CIs over explained instances (2000 resamples) for all headline cell estimates; paired bootstraps for comparisons; what is and is not resampled is stated in Sec.~3 and App.~A. Intervals are conditional on the fitted model and split."),
 ("Yes", "Appendix A and README: CPU-only, 4 cores of a shared host (cgroup quota), runtime per phase, total model evaluations and CPU-hours (Sec.~4)."),
 ("Yes", "Only public datasets and open-source software were used; no human subjects; no deviation from the code of ethics is known."),
 ("Yes", "Section 6 notes that explanations support high-stakes decisions: our results caution against reading single-run explanations as more stable than their background/model dependence, and that an `adequate' repeat verdict does not certify the explanation's faithfulness or fairness."),
 ("NA", "No models or data with a high risk of misuse are released."),
 ("Yes", "Appendix A names datasets, licences (UCI CC BY 4.0, OpenML public, folktables MIT, Census PUMS public) and the MIT-licensed Leverage SHAP code that is vendored and cited."),
 ("Yes", "No new datasets or models; the released code is documented in the README."),
 ("NA", "No crowdsourcing or human-subject research."),
 ("NA", "No human-subject research."),
 ("Yes", "Appendix A (``Use of LLMs''): the research, code and manuscript were produced by an autonomous LLM-based agent working unattended; all reported numbers come from executed code."),
]
it = iter(A)
def fill_ans(m):
    a, _ = next(it_a); return "Answer: \\answer%s{}" % a
def fill_just(m):
    _, j = next(it_j); return "Justification: " + j
it_a = iter(A); it_j = iter(A)
src = re.sub(r"Answer: \\answerTODO\{\}", fill_ans, src)
src = re.sub(r"Justification: \\justificationTODO\{\}", fill_just, src)
assert "TODO" not in src
open("/work/paper/checklist_body.tex", "w").write(src)
print("ok")
