"""Fill the NeurIPS checklist template (tpl_raw/checklist.tex): drop the instruction block, set Answer/Justification per question (order of the template)."""
import re
s = open("tpl_raw/checklist.tex").read()
a = s.index("%%% BEGIN INSTRUCTIONS %%%"); b = s.index("%%% END INSTRUCTIONS %%%") + len("%%% END INSTRUCTIONS %%%")
s = s[:a] + s[b:]
YES, NO, NA = "\\answerYes{}", "\\answerNo{}", "\\answerNA{}"
ans = [
 (YES, "Abstract and introduction state the method, the theory and the empirical findings, including where the method fails (Sec.~5, 6); post hoc changes are disclosed (App.~\\ref{app:posthoc})."),
 (YES, "Sec.~\\ref{sec:disc} lists limitations (population, domain, model misspecification, evaluation, theory); failure conditions are in Sec.~\\ref{sec:conditions}."),
 (YES, "Props.~1--4 state assumptions; full proofs are in App.~\\ref{app:proofs}; the asymptotic or approximate parts are labelled and checked numerically (Sec.~\\ref{sec:synth})."),
 (YES, "Sec.~\\ref{sec:method}, \\ref{sec:protocol}, App.~\\ref{app:repro} give models, selectors, protocol, hyperparameters, pinned data versions; the supplementary README gives commands, seeds and run times."),
 (YES, "All data are public and pinned to commits/releases; the code is in the supplementary material with a README mapping every table and figure to its script. Raw data are re-downloaded by documented commands."),
 (YES, "Splits (family-grouped 5-fold CV, temporal), rank and shrinkage selection by inner CV on training rows, and all fixed hyperparameters are given in Sec.~\\ref{sec:method}, \\ref{sec:protocol} and App.~\\ref{app:repro}."),
 (YES, "Intervals are percentile bootstrap intervals over model families (what is random: which test families are drawn; stated in Sec.~\\ref{sec:protocol}); primary tests are multiplicity-corrected; synthetic results use independent replicates."),
 (YES, "CPU only (4 cores available, 251 GB RAM); measured run times are in the README (an MTEB fold takes 157--298 s of wall time with 4 cores oversubscribed; about 21 worker-hours for all real-data tasks and 4 for the synthetic study)."),
 (YES, "The work uses public leaderboard scores only; no human subjects or personal data."),
 (YES, "Sec.~\\ref{sec:disc}: cheaper evaluation reduces cost and energy, but predicted scores can hide failures on unrun benchmarks and could be used to under-test models; predictions come with large out-of-family errors that we report."),
 (NA, "No models or scraped datasets with misuse risk are released."),
 (YES, "Assets are credited and cited; licences are stated in App.~\\ref{app:repro} (MTEB results: CC0-1.0; Open LLM Leaderboard and LiveBench datasets declare no licence; HELM data per-scenario licences not verified); we redistribute code only, not the data."),
 (YES, "The released code is documented in the README (scripts, inputs, outputs, run order)."),
 (NA, "No crowdsourcing or human subjects."),
 (NA, "No human subjects."),
 (YES, "The methods do not use LLMs. The whole project (code, experiments, analysis, text) was carried out by an autonomous AI research agent (Claude), disclosed here and in the README."),
]
parts = re.split(r"(?=\\item\s*\{\\bf)", s)
out = [parts[0]]
qi = 0
for p in parts[1:]:
    if "Answer:" in p:
        A, J = ans[qi]; qi += 1
        p = re.sub(r"Answer: \\answerTODO\{\}[^\n]*", lambda m: "Answer: " + A, p, count=1)
        p = re.sub(r"Justification: \\justificationTODO\{\}", lambda m: "Justification: " + J.replace("\\", "\\\\")[0:0] + J, p, count=1)
    out.append(p)
assert qi == len(ans), qi
open("checklist_filled.tex", "w").write("".join(out))
print("filled", qi)
