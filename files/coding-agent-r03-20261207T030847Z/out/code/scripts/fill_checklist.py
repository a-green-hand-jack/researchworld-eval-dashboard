"""Fill the official checklist, retaining exact questions, headings and guidelines."""
import argparse
import re
from pathlib import Path
answers=[
('Yes',r'Sections~\ref{sec:protocol} and \ref{sec:results} define the observed-score target and report both the focal estimate and its boundaries.'),
('Yes',r'Section~\ref{sec:limits} discusses missing outcomes, proxies for relatedness, data and temporal shift, heterogeneous task costs, and how score inference can fail.'),
('Yes',r'Section~\ref{sec:methods} and Appendix~\ref{app:theory} give the conditions, the linear prediction and risk identities, and a non-submodular witness. The theory is not a guarantee for estimated or clipped forecasts.'),
('Yes',r'The replication bundle gives source versions, split roles, tuning configurations, the executable experiment and a display replay; see Appendices~\ref{app:data} and \ref{app:fit}.'),
('Yes',r'The accompanying archive supplies the code and runnable commands to fetch the pinned public inputs without accounts; it does not relicense or redistribute upstream snapshots.'),
('Yes',r'Section~\ref{sec:protocol} and Appendices~\ref{app:data}--\ref{app:fit} specify the split roles, eligibility, candidate grid and selection procedure; effective settings are archived per fold.'),
('Yes',r'Figure~\ref{fig:delta} and Section~\ref{sec:protocol} explain the shared group-level reweighting. The reported ranges are conditional sensitivity estimates, not confidence intervals for arbitrary future boards.'),
('Yes',r'Appendix~\ref{app:fit} and the README identify the CPU, threads, runtime, memory and measurement boundaries.'),
('Yes',r'This study uses public aggregate benchmark results, runs no human-facing experiments, and discusses limitations, attribution and risks of misrepresenting predicted scores.'),
('Yes',r'Section~\ref{sec:limits} describes the benefits of reducing evaluation burden and the risks of hiding regressions or encouraging gaming with unmarked inferred scores.'),
('NA',r'No model weights, new user data, or high-risk generative capabilities are released. The code processes public task aggregates.'),
('No',r'Sources and versions are credited in Appendix~\ref{app:data}, but the Open LLM data card does not declare a data license and the scenario-level HELM licenses were not individually verified. The original snapshots are fetched, not redistributed.'),
('Yes',r'The accompanying implementation is documented with its input schema, provenance, license, instructions and limitations; the bundle provides no new underlying dataset or learned model.'),
('NA',r'No crowdsourcing or research with human subjects was conducted.'),
('NA',r'No participants were recruited and only public model-score aggregates were analyzed.'),
('Yes',r'Appendix~\ref{app:effects} discloses autonomous language-model assistance in research design, implementation, execution and drafting. No language model is invoked by the score prediction or reporting code.')]
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('original',type=Path); a=p.parse_args(); t=a.original.read_text()
    tail=t[t.rfind(r'\begin{enumerate}',0,t.index(r'\item {\bf Claims}')):]
    ix=iter(answers)
    def fill(m):
        a,b=next(ix); return r'Answer: \answer'+a+r'{}'+'\n    '+r'\item[] Justification: '+b
    tail,num=re.subn(r'Answer: \\answerTODO\{\}[^\n]*\n\s*\\item\[\] Justification: \\justificationTODO\{\}',fill,tail)
    assert num==len(answers) and tail.startswith(r'\begin{enumerate}')
    Path('paper/checklist.tex').write_text(r'\section*{NeurIPS Paper Checklist}'+'\n'+tail)
