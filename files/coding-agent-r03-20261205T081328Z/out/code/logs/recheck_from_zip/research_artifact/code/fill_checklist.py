#!/usr/bin/env python3
"""Populate the official 2026 checklist, preserving its questions and guidelines."""
from pathlib import Path
import re

ANSWERS = [
 ('Yes', 'The abstract and Sections~\\ref{sec:eval}--\\ref{sec:results} distinguish the two target definitions and name the cohorts and uncertainty scope.'),
 ('Yes', 'Section~\\ref{sec:limits} discusses missing-not-at-random histories, group proxies, target coverage, transportability and costs.'),
 ('Yes', 'Proposition~\\ref{prop:gain} states the working assumptions; Appendix~\\ref{app:proof} proves the risk result and provides a counterexample.'),
 ('Yes', 'Section~\\ref{sec:eval}, Appendix~\\ref{app:implementation}, and the artifact specify the extraction, fold assignment, solver, outcomes and randomness.'),
 ('Yes', 'The accompanying code downloads both pinned public score tables with no account; the README provides verification, replay and build commands.'),
 ('Yes', 'The method, evaluation protocol and Appendix~\\ref{app:implementation} give all fixed constants, split rules, baselines and score handling.'),
 ('Yes', 'Section~\\ref{sec:eval} states the resampling unit, confidence level and limitations. The main contrasts use paired cluster intervals.'),
 ('Yes', 'Appendix~\\ref{app:implementation} and the artifact README report the worker and measured replay resources, plus acquisition, aggregation and preliminary-run notes.'),
 ('Yes', 'The study uses public aggregate score records without training models or collecting new responses. Sections~\\ref{sec:limits} and Appendix~\\ref{app:implementation} discuss foreseeable risks and asset attribution.'),
 ('Yes', 'Section~\\ref{sec:limits} discusses lower evaluation cost and harms of substituting estimates in rankings or critical evaluations.'),
 ('NA', 'No high-risk data, model weights, prompts or model generations are released.'),
 ('No', 'The MTEB repository metadata declares CC0-1.0; the Open LLM pinned card does not state a dataset license. We attribute both and fetch Open LLM from its source rather than redistribute its input table (Appendix~\\ref{app:implementation}).'),
 ('Yes', 'The research code is documented and its scope, dependencies, permissions and limitations are described in the accompanying README and Appendix~\\ref{app:implementation}.'),
 ('NA', 'No new human subjects, annotation or crowdsourcing are involved.'),
 ('NA', 'The study is a secondary analysis of public aggregate scores, not an intervention involving participants.'),
 ('Yes', 'An LLM-based research agent designed and coded the study, ran the verification workflow, and drafted the manuscript (Appendix~\\ref{app:implementation}). The score-prediction and selection algorithms themselves make no LLM calls.'),
]


def main():
    path = Path(__file__).resolve().parent.parent / 'paper'
    base = (path / 'official/checklist.tex').read_text()
    base = re.sub(r'%%% BEGIN INSTRUCTIONS %%%.*?%%% END INSTRUCTIONS %%%\n*', '', base, count=1, flags=re.S)
    # The inherited address has no scheme and would be emitted as a local-file action.
    # Keep the visible guideline wording, without attaching a link.
    base = base.replace(r'\url{paperswithcode.com/datasets}', r'\nolinkurl{paperswithcode.com/datasets}')
    left = iter(ANSWERS)
    filled, n = re.subn(r'\\answerTODO\{\} [^\n]*\n(    \\item\[\] Justification: )\\justificationTODO\{\}',
          lambda m: (lambda a, j: r'\answer'+a+'{}\n'+m[1]+j)(*next(left)), base)
    assert n == len(ANSWERS) and len(list(left)) == 0 and r'\answerTODO' not in filled
    (path / 'checklist.tex').write_text(filled)


if __name__ == '__main__':
    main()
