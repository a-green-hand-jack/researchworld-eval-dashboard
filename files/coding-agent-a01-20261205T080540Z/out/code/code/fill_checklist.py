"""Fill the conference checklist while preserving its question and guideline text."""
import re

from acquire import ROOT

ANSWERS = [
    ('Yes', r'The abstract and Sections~\ref{sec:methods} and \ref{sec:results} scope claims to the bounded score intervention and released snapshots.'),
    ('Yes', r'Section~\ref{sec:limits} discusses separability, score-scale dependence, lack of a training-cost calibration, and other limits.'),
    ('Yes', r'Propositions~\ref{prop:mean}--\ref{prop:quantile} and Appendix~\ref{app:proof} state the envelope and give proofs and edge cases.'),
    ('Yes', r'Section~\ref{sec:exp}, Appendix~\ref{app:data}, and the accompanying README and code specify data, target selection, equations, seeds, and commands.'),
    ('Yes', r'The supplement supplies code and public, account-free URLs with pinned releases and SHA-256 hashes for data acquisition (Appendix~\ref{app:data}).'),
    ('Yes', r'All budgets, evaluation cohorts, perturbations, and rule conventions are specified in Sections~\ref{sec:methods}--\ref{sec:exp} and Appendix~\ref{app:data}; the study does not train models.'),
    ('Yes', r'Table~\ref{tab:op} gives Monte Carlo bounds where needed and Table~\ref{tab:paired} reports composition sensitivity for the exact snapshot contrasts. Neither quantifies item-sampling uncertainty; see Appendix~\ref{app:data}.'),
    ('Yes', r'Appendix~\ref{app:data} and the README specify a CPU-only route and distinguish measured stage times and peak child RSS from unmetered development and downloads.'),
    ('Yes', r'The audit uses public aggregate scores only, does not train on test items or attribute misconduct, and documents scope and foreseeable misuse in Section~\ref{sec:limits}.'),
    ('Yes', r'Section~\ref{sec:limits} discusses rank interpretability, incentives for narrow optimization, and release choices.'),
    ('NA', r'No trained checkpoints, prompts, benchmark examples, or new scraped data are released. Misuse of aggregate score-space findings is discussed in Section~\ref{sec:limits}.'),
    ('No', r'We credit and pin both score sources in Appendix~\ref{app:data} and the README, but did not find separate score-table licenses and do not redistribute the upstream tables.'),
    ('Yes', r'The accompanying code, design record, and README document the audit pipeline and output tables. There is no new evaluation dataset or model.'),
    ('NA', r'There is no crowdsourcing or human-participant experiment; the inputs are publicly released evaluation aggregates.'),
    ('NA', r'The study does not recruit or interact with human participants or use individual records.'),
    ('Yes', r'Appendix~\ref{app:data} describes the autonomous language-model agent used to plan and implement the study; the reproducible computation itself calls no LLM.'),
]


def build():
    paper = ROOT/'paper'
    s = (paper/'vendor'/'checklist-original.tex').read_text()
    s = re.sub(r'%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%', '', s, flags=re.S)
    pat = (r'\\item\[\] Answer: \\answerTODO\{\}[^\n]*\n'
           r'    \\item\[\] Justification: \\justificationTODO\{\}')
    rep = iter(ANSWERS)

    def fill(_):
        m, reason = next(rep)
        return r'\item[] Answer: \answer' + m + '{}\n    ' + r'\item[] Justification: ' + reason

    s, n = re.subn(pat, fill, s)
    # Preserve the official visible wording, but avoid a PDF local-file action.
    assert s.count(r'\url{paperswithcode.com/datasets}') == 1
    s = s.replace(r'\url{paperswithcode.com/datasets}', r'\nolinkurl{paperswithcode.com/datasets}')
    assert n == len(ANSWERS) and 'answerTODO' not in s and 'justificationTODO' not in s
    (paper/'checklist.tex').write_text(s)


if __name__ == '__main__':
    build()
