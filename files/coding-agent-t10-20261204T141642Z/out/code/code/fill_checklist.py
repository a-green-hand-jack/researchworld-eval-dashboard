"""Fill the checked-in, unmodified NeurIPS 2026 checklist template."""
from pathlib import Path
import re

answers = [
    ('Yes', r'The abstract and Secs.~\ref{sec:results}--\ref{sec:discussion} distinguish finite-pool gains, small-sample tradeoffs, and no universal improvement.'),
    ('Yes', r'Sec.~\ref{sec:discussion} discusses sampling assumptions, choice of split, numerical and computational limitations, and external validity.'),
    ('Yes', r'Theorems~\ref{thm:exact} and~\ref{thm:width} list their assumptions; the corresponding proofs are in Appendices~\ref{app:proof1} and~\ref{app:proof2}.'),
    ('Yes', r'Sec.~\ref{sec:experiments}, Appendix~\ref{app:details}, and the replication bundle specify the pools, draws, software, metrics, and baselines.'),
    ('Yes', r'The accompanying files include the source, downloadable-data checksum, generated results, dependency versions, and explicit reproduction commands; see \texttt{README.md}.'),
    ('Yes', r'Appendix~\ref{app:details} gives the training split, outcome definition, model parameters, score binning, random seeds, and comparator formulas.'),
    ('Yes', r'Fig.~\ref{fig:paired} and Appendix~\ref{app:mc} report pointwise Monte Carlo intervals over repeated labeling designs with fixed pool and scores.'),
    ('Yes', r'Appendix~\ref{app:details} and \texttt{README.md} report hardware, memory, total and per-setting times, and exploratory work.'),
    ('Yes', r'We reviewed the code of ethics. This is a statistical experiment on simulated data and an attributed public wine dataset, without personal information, recruitment, or claims of subgroup guarantees.'),
    ('Yes', r'Sec.~\ref{sec:discussion} addresses benefits for auditing and risks of design misuse or hiding subgroup uncertainty.'),
    ('NA', r'No high-risk generator, scraped data, or sensitive data are released.'),
    ('Yes', r'Appendix~\ref{app:details} and \texttt{README.md} name the dataset and software sources, license conditions, and versions.'),
    ('Yes', r'The accompanying \texttt{README.md} documents the new engine, replay and reporting code, with its limitations and usage conditions. No new human-derived data were collected.'),
    ('NA', r'No recruitment, annotation, or human-subject intervention was conducted; the archival wine data contain measurements on wines.'),
    ('NA', r'The research used synthetic populations and public non-personal measurements on wines and recruited no participants.'),
    ('Yes', r'An autonomous LLM research agent designed and implemented the study, ran the evaluations, checked the outputs, and wrote the paper. No LLM was used as an interval input, labeler, or the predictor in the experiments.'),
]
s = Path('template/checklist.tex').read_text()
s = re.sub(r'%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%', '', s, flags=re.S)
pattern = re.compile(r'\\answerTODO\{\}[^\n]*\n(\s*\\item\[\] Justification: )\\justificationTODO\{\}')
assert len(pattern.findall(s)) == len(answers)
items = iter(answers)
def replace(match):
    ans, why = next(items)
    return '\\answer'+ans+'{}\n'+match.group(1)+why
Path('checklist_filled.tex').write_text(pattern.sub(replace,s))
