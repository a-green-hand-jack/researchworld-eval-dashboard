"""Fill the upstream NeurIPS 2026 checklist without changing questions."""
import argparse
import re
from pathlib import Path

ANSWERS = [
    ('Yes', r'The claims in the abstract and introduction are restricted to observed positive three-part targets and the stated synthetic regimes (Sections~\ref{sec:design} and \ref{sec:results}).'),
    ('Yes', r'Section~\ref{sec:discussion} discusses study scope, failure modes including zeros and noisy targets, and dimensional scaling.'),
    ('Yes', r'Sections~\ref{sec:reliability} and \ref{sec:size} state the assumptions and proofs. Appendix~\ref{app:details} derives the area density.'),
    ('Yes', r'Section~\ref{sec:design} and Appendix~\ref{app:details} specify the simulation, evaluation, and comparisons; the supplement includes runnable code and independent case checks.'),
    ('Yes', r'The supplement contains the generator, case data, scripts, and replay instructions. There are no external data to acquire.'),
    ('Yes', r'Sections~\ref{sec:cal} and \ref{sec:design} and Appendix~\ref{app:details} give the fixed forecasts, generator, thresholds, and split and evaluation structure. There is no model fitting.'),
    ('Yes', r'Section~\ref{sec:design} and display captions give the uncertainty procedures, pairing, and independent replication unit. Appendix~\ref{app:audit} checks numerical resolution.'),
    ('Yes', r'Appendix~\ref{app:details} gives the processor and timing scope; the supplement records the single-thread replay and retained storage. Peak memory was not measured.'),
    ('Yes', r'The evaluation uses synthetic responses, with no personal or human-subject data; scope and limitations are reported, and the experimental outputs are traceable to code.'),
    ('Yes', r'Section~\ref{sec:discussion} discusses both the value of exposing subgroup failures and the risk of misleading users about fairness or actionable uncertainty.'),
    ('NA', r'The work releases only a small synthetic benchmark and evaluation code, no such data or model.'),
    ('NA', r'No existing experimental data, model, or third-party implementation is used beyond the listed general-purpose software libraries. The official conference style is credited separately.'),
    ('Yes', r'The new benchmark code and generated case data are documented in the supplement and Appendix~\ref{app:details}.'),
    ('NA', r'There is no crowdsourcing or human-subject research.'),
    ('NA', r'There is no human-subject research.'),
    ('Yes', r'Appendix~\ref{app:details} declares the language model research agent\textquotesingle s role in design, implementation, verification and writing. No language model is part of the numerical procedures.')]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stock',type=Path)
    ap.add_argument('out',type=Path)
    a=ap.parse_args()
    txt=re.sub(r'%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%\n+', '', a.stock.read_text(),flags=re.S)
    answers=iter(ANSWERS)
    pat=r'\\item\[\] Answer: \\answerTODO\{\}[^\n]*\n\s*\\item\[\] Justification: \\justificationTODO\{\}'
    def fill(m):
        ans,j=next(answers)
        return '\\item[] Answer: \\answer'+ans+'{}\n    \\item[] Justification: '+j
    txt, hits=re.subn(pat,fill,txt)
    assert hits==len(ANSWERS) and 'TODO' not in txt
    # The legacy address redirects to a generic trending-paper page. Keep the literal
    # text in the stock guidelines, but do not create a misleading PDF action.
    txt=txt.replace(r'\url{paperswithcode.com/datasets}',r'\nolinkurl{paperswithcode.com/datasets}')
    a.out.write_text(txt)


if __name__=='__main__':
    main()
