"""Populate the official NeurIPS 2026 checklist from its upstream ZIP.
The populated LaTeX is distributed; this maintenance script is not needed to build.
"""
import argparse
from pathlib import Path
import re
from zipfile import ZipFile

ANSWERS = [
('Yes', r'The abstract, Section~\ref{sec:intro}, and Section~\ref{sec:discussion} restrict the claims to the tested model, task and budget.'),
('Yes', r'Section~\ref{sec:discussion} addresses limits of the design, estimand and proposed explanation.'),
('Yes', r'The expressivity construction and its assumptions are given with Equation~\ref{eq:model}. The main results are empirical.'),
('Yes', r'Section~\ref{sec:methods}, Appendix~\ref{app:repro}, and the reproduction README specify the data generator, training, seeds and estimands.'),
('Yes', r'The archive includes the generator, original traces, pinned packages, and commands for full retraining and saved-observation replay (Appendix~\ref{app:repro}).'),
('Yes', r'Section~\ref{sec:methods} and Appendix~\ref{app:repro} detail pilot selection, the splits, optimization and scoring.'),
('Yes', r'Section~\ref{sec:methods} defines paired seed-level intervals, including exact simultaneous incidence sets and bootstrap and paired-$t$ intervals for fit.'),
('Yes', r'Appendix~\ref{app:repro}, the README and the run logs separate CPU and wall time, worker RSS, machine limits and suggested headroom.'),
('Yes', r'The study is synthetic, contains no personal information and releases auditable evidence; see Section~\ref{sec:discussion} and Appendix~\ref{app:repro}.'),
('Yes', r'Section~\ref{sec:discussion} discusses the evaluation benefit and the risk of extrapolating a toy task to consequential decisions.'),
('NA', 'There are no high-risk data or models; the artifacts concern classifiers over residues modulo a small prime.'),
('Yes', 'No third-party data, model weights or experiment scripts are used. The README credits the conference template and lists the software dependencies and license sources.'),
('Yes', r'The README accompanying the synthetic generator, code, raw observations and paper explains their schema, provenance and use (Appendix~\ref{app:repro}).'),
('NA', 'No crowdsourcing or human participants were involved.'),
('NA', 'No human participants or personal data were involved.'),
('Yes', r'Appendix~\ref{app:repro} describes the autonomous agent\textquotesingle s role in designing and implementing the experiment, analyzing results and writing the manuscript.'),
]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('official_zip',type=Path); parser.add_argument('--out',type=Path,default=Path('paper/checklist.tex'))
    args=parser.parse_args()
    with ZipFile(args.official_zip) as z:
        src=z.read('checklist.tex').decode()
    src,n=re.subn(r'%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%\s*','',src,flags=re.S); assert n==1
    ans=iter(ANSWERS)
    def fill(_):
        flag,msg=next(ans)
        return r'\answer'+flag+'{}\n    '+r'\item[] Justification: '+msg
    out,n=re.subn(r'\\answerTODO\{\}[^\n]*\n\s*\\item\[\] Justification: \\justificationTODO\{\}',fill,src)
    assert n==len(ANSWERS)
    # Preserve the official visible wording, but give the inherited bare URL a valid scheme.
    out,n=re.subn(r'\\url\{paperswithcode\.com/datasets\}',lambda _:r'\href{https://paperswithcode.com/datasets}{\nolinkurl{paperswithcode.com/datasets}}',out)
    assert n==1
    args.out.write_text(out)

if __name__=='__main__':
    main()
