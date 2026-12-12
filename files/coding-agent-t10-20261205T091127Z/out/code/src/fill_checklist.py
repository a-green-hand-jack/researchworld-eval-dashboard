"""Fill the official 2026 checklist while preserving questions and guidelines."""
import re
from pathlib import Path
from zipfile import ZipFile

answers = [
    ('Yes', r'Sections~\ref{sec:method} and \ref{sec:theory} specify the conditional design and asymptotic regime. Section~\ref{sec:experiment} reports conditional gains and counterexamples.'),
    ('Yes', r'Section~\ref{sec:limitations} discusses binary-score scope, labeling design, exactness versus sharpness, computational extensions, and generalization.'),
    ('Yes', r'The design and coverage proof are in Section~\ref{sec:method}; the width limit is stated in Section~\ref{sec:theory} and proved in Appendix~\ref{sec:proof}.'),
    ('Yes', r'Section~\ref{sec:experiment} and Appendix~\ref{sec:implementation} specify cohorts, label draws, baselines, and estimands. The accompanying artifact pins the source, exact configurations, and seeds.'),
    ('Yes', r'The supplemental artifact provides the pinned public data, code, raw sufficient-statistic draws, PDF source, and end-to-end replay instructions.'),
    ('Yes', r'Section~\ref{sec:experiment}, the cohort table, and the artifact specify the disjoint split, fixed logistic hyperparameters and threshold, design cells, and inference draws.'),
    ('Yes', r'Table~\ref{tab:main}, Figure~\ref{fig:cross}, and Appendix~\ref{sec:full} report pointwise Monte Carlo intervals for repeated label sampling, with paired width comparisons.'),
    ('Yes', r'Appendix~\ref{sec:full} and the artifact README describe CPU-only execution; the run manifests and timing logs give stage times and process peak memory.'),
    ('Yes', r'The work uses synthetic populations and a public non-personal benchmark, records all primary design cells, and states coverage and misuse limitations.'),
    ('Yes', r'Section~\ref{sec:limitations} discusses lowering measurement burden in audits and the harms of overconfidence if the design is ignored or results are generalized.'),
    ('NA', r'We do not release a high-risk model or scrape new data. The only external dataset contains public wine records.'),
    ('Yes', r'Appendix~\ref{sec:implementation} cites the UCI Wine Quality record and its CC BY 4.0 license. The artifact README records the attribution and distinguishes the upstream template.'),
    ('Yes', r'The artifact documents the generated synthetic cohorts, code, and evidence files with their provenance, limitations, and licensing terms. No new personally contributed data were collected.'),
    ('NA', r'No crowdsourcing or new research with human subjects was performed.'),
    ('NA', r'No study participants were recruited or intervened on; the benchmark is a public collection of wine records.'),
    ('Yes', r'Appendix~\ref{sec:implementation} discloses the autonomous language-model coding agent\textquotesingle s role in design, implementation, and writing. No language model is used by the interval procedure or the wine scoring model.'),
]
root = Path(__file__).resolve().parents[1]
with ZipFile(root/'vendor/NeurIPS2026.zip') as z:
    checklist = z.read('checklist.tex').decode()
checklist = re.sub(r'%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%\s*', '', checklist, flags=re.S)
choices = iter(answers)
checklist, count = re.subn(r'\\answerTODO\{\}[^\n]*\n(\s*\\item\[\] Justification: )\\justificationTODO\{\}',
    lambda m: (lambda a: r'\answer'+a[0]+r'{}'+'\n'+m[1]+a[1])(next(choices)), checklist)
assert count == len(answers)
# Preserve the stock address text; do not generate a relative PDF URI.
checklist = checklist.replace(r'\url{paperswithcode.com/datasets}', r'\nolinkurl{paperswithcode.com/datasets}')
(root/'paper/checklist.tex').write_text(checklist)
