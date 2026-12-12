"""Fill the official NeurIPS 2026 checklist without changing its questions or guidance."""
from pathlib import Path
import re

answers = [
   ('Yes',r'The abstract and Sections~\ref{sec:method} and~\ref{sec:results} distinguish the finite-panel targets and split-conditional evidence from more general model claims.'),
   ('Yes',r'Section~\ref{sec:discussion} discusses the limited model and decoder, benchmark sampling, contamination, and data reuse.'),
   ('Yes',r'Propositions~\ref{prop:bias} and~\ref{prop:audit} state the sampling and score assumptions and give proofs in the main text and Appendix~\ref{app:proof}.'),
   ('Yes',r'Section~\ref{sec:experiments} and Appendix~\ref{app:implementation} describe the evaluation; the artifact includes the original predictions, audit implementation, and end-to-end commands.'),
   ('Yes',r'The artifact includes code, derived data, hashes, and version-pinned acquisition commands for the public checkpoint and benchmark. No private service is needed.'),
   ('Yes',r'Section~\ref{sec:experiments} specifies the tuning, audit, and simulation designs; Appendix~\ref{app:implementation} lists the prompt bank and decoder.'),
   ('Yes',r'Section~\ref{sec:experiments} defines the sources of variation and interval construction. Figure~\ref{fig:optimism} and Tables~\ref{tab:score}--\ref{tab:decisions} include split-conditional Monte Carlo intervals; the simulation display distinguishes across-panel ranges.'),
   ('Yes',r'Appendix~\ref{app:implementation} gives the CPU worker, timing, and inference volume; the artifact documents timing and resource scopes, including engineering probes.'),
   ('Yes',r'The NeurIPS Code of Ethics was reviewed; the study uses a public benchmark and an open checkpoint and does not recruit participants or use private data.'),
   ('Yes',r'Section~\ref{sec:discussion} addresses reduced benchmark overstatement and the risk of misreading certification as evidence about deployment safety or fairness.'),
   ('NA',r'We do not release a new pretrained model, free-form generated text, or newly scraped data. Released predictions are multiple-choice labels.'),
   ('Yes',r'Appendix~\ref{app:implementation} and the artifact credit the checkpoint, benchmark, and runtime, with source, version, and license information.'),
   ('Yes',r'The new code and derived prediction and simulation evidence are documented, including the scoring schema, intended use, and limitations.'),
   ('NA',r'No crowdsourcing or human-subject experiment was conducted.'),
   ('NA',r'No participants were contacted, recruited, or studied.'),
   ('Yes',r'Section~\ref{sec:experiments} and Appendix~\ref{app:implementation} specify local Qwen inference. An autonomous LLM research agent also designed and executed the study and generated the code and manuscript; the artifact records the checks and actual runs.'),
]
s = Path('template/checklist.tex').read_text()
header = s.splitlines()[0]
start = s.rfind(r'\begin{enumerate}',0,s.index(r'\item {\bf Claims}'))
assert start>=0
s = header+'\n\n'+s[start:]
pattern = r'\\answerTODO\{\}[^\n]*\n(\s*\\item\[\] Justification: )\\justificationTODO\{\}'
i=iter(answers)

def fill(m):
    yn,why=next(i)
    return '\\answer'+yn+'{}\n'+m[1]+why

s,n=re.subn(pattern,fill,s)
assert n==len(answers)
# The inherited bare Papers With Code address now redirects to an unrelated index.
# Preserve the printed guideline; do not create this obsolete annotation.
s=s.replace(r'\url{paperswithcode.com/datasets}',r'\nolinkurl{paperswithcode.com/datasets}')
Path('checklist.tex').write_text(s)
