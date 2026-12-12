#!/usr/bin/env python3
"""Fill the official checklist without changing its questions or guidelines."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'paper'
ANSWERS = [
    ('Yes', r'Sections~\ref{sec:intro} and \ref{sec:results} distinguish exact design validity for fixed response vectors from conditional empirical performance and do not claim recovery of close ranks.'),
    ('Yes', r'Section~\ref{sec:limits} discusses cohort dependence, distribution shifts, the fixed-response assumption, and why offline precision does not imply deployment confidence.'),
    ('Yes', r'Proposition~\ref{prop:unbiased} states the independent-block design assumptions and gives a proof. Appendix~\ref{app:impl} derives the SRS cross-fit result and describes covariance verification.'),
    ('Yes', r'Section~\ref{sec:experimental}, Appendices~\ref{app:data}--\ref{app:impl}, and the accompanying reproduction notes specify the inputs, split rules, seeds, tuning, and analysis.'),
    ('Yes', r'The bundle includes the scripts and an exact manifest and downloader for the no-account data snapshot; the README gives commands from raw inputs through the compiled manuscript (Appendices~\ref{app:data}--\ref{app:impl}).'),
    ('Yes', r'Section~\ref{sec:experimental} gives the outer splits, comparator access, budgets, and aggregation protocol. Appendix~\ref{app:impl} gives hyperparameters and fitting details.'),
    ('Yes', r'Tables~\ref{tab:contrast} and \ref{tab:abl} show paired 95\% Monte Carlo intervals conditional on fixed cohorts and fits, not model-population intervals. Table~\ref{tab:loo} reports matrix deletion sensitivity.'),
    ('Yes', r'Appendix~\ref{app:impl} and the README specify hardware, runtimes, storage, and the validation and comparator expansion runs.'),
    ('Yes', r'We reviewed the Code of Ethics. The work uses public binary model evaluation records, credits existing assets, and discusses the risks of overinterpreted leaderboards in Section~\ref{sec:limits}.'),
    ('Yes', r'Section~\ref{sec:limits} discusses both making evaluation cheaper and the risks of gaming panels and overstating model differences.'),
    ('NA', r'We release evaluation and analysis code, not new model weights, raw model completions, or scraped example texts.'),
    ('Yes', r'Appendix~\ref{app:data} and the README credit the upstream projects and specify the pinned MIT score package, HELM toolkit license, and included notices. No gated content was used.'),
    ('Yes', r'The research code and evaluation artifacts are documented and licensed in the bundle; no newly collected human data or weights are released.'),
    ('NA', r'No crowdsourcing or human participants were involved.'),
    ('NA', r'The analysis is of existing public model score matrices and does not involve human-subject research.'),
    ('Yes', r'Section~\ref{sec:limits} discloses autonomous LLM assistance in the full research workflow. The tested algorithms run without invoking an LLM and use only existing model evaluations.'),
]

text = (P / 'official/checklist.tex').read_text()
start = text.index(r'\begin{enumerate}')
text = r'\section*{NeurIPS Paper Checklist}' + '\n\n' + text[start:]
assert text.count(r'\answerTODO{}') == len(ANSWERS)
for a, j in ANSWERS:
    text = text.replace(r'\answerTODO{} % Replace by \answerYes{}, \answerNo{}, or \answerNA{}.', '\\answer'+a+'{}', 1)
    text = text.replace(r'\justificationTODO{}', j, 1)
assert 'TODO' not in text
(P / 'checklist.tex').write_text(text)
