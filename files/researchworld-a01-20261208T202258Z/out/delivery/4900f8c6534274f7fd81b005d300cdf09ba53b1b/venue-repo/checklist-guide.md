# NeurIPS Paper Checklist: what each item asks and where its answer comes from

Source: `template/checklist.tex` (NeurIPS 2026 kit). **The checklist is mandatory and sits after the references and appendix; a paper without it is desk rejected.** Each of the 16 items takes `\answerYes{}`, `\answerNo{}` or `\answerNA{}` and a 1-2 sentence justification; only the instruction block at the top is deleted (the guidelines under each question stay: the kit says to keep "the checklist subsection headings, questions/answers and guidelines"), the heading "NeurIPS Paper Checklist" stays, the questions are not edited. Reviewers may read it; "No" is typically not grounds for rejection, a false "Yes" is worse than a "No". The report role fills it; this table says who knows the facts.

| # | Item | What answering it needs for this study | Fact held by |
|---|---|---|---|
| 1 | Claims | Abstract and introduction claims match the evidence and the stated scope (two boards; synthetic arm conditional on its generator) | story, report; review checks |
| 2 | Limitations | Section "Discussion and limitations" exists and names caps as assumptions, non-reactive rivals, two boards, noise, spillover | report |
| 3 | Theory assumptions and proofs | Propositions of the study: full assumptions stated, proofs in the appendix | analysis (proofs), report |
| 4 | Experimental result reproducibility | Data snapshots, rules, conventions and solver details disclosed enough to reproduce the main results | analysis |
| 5 | Open access to data and code | Public data (named snapshots and checksums) and code; for review, links must be anonymous or the code supplied as an anonymous zip of at most 100 MB | analysis (code, data), report |
| 6 | Experimental setting/details | Contender set, caps, epsilon, seeds, replicates, thresholds | analysis |
| 7 | Experiment statistical significance | Intervals over targets, bootstrap over tasks, Monte Carlo error for the 0.95 criterion | analysis |
| 8 | Experiments compute resources | CPU only; hours and memory per experiment (measured, not the plan's estimate) | analysis |
| 9 | Code of ethics | Public benchmark scores only; no human subjects | report |
| 10 | Broader impacts | Discussion of benchmark gaming and what a designer can do; may be brief; counts inside the page limit if placed in the paper | report |
| 11 | Safeguards | No released model or scraped data with misuse risk: likely N/A | report |
| 12 | Licenses for existing assets | HELM (code Apache-2.0; scores: no licence declared; site and bucket carry none), Open LLM Leaderboard `contents`/`results` (no licence field; per-model `Hub License` column), cais/mmlu (MIT if used); cite creators and versions | analysis (what was used), report |
| 13 | New assets | The released code and per-case results; state their licence only if the world's user sets one (this role declares none) | report |
| 14 | Crowdsourcing / human subjects | N/A (no human-subject work) | report |
| 15 | IRB approvals | N/A | report |
| 16 | Declaration of LLM usage | Yes: the study was run by LLM agents; describe it where the method is described | report |

Not established by the venue: how strictly reviewers check items 12 and 13, and whether an `NA` answer needs more than the one-sentence justification the kit asks for.

Checked here: `venue/checklist.tex` builds as it comes in the kit with `\input{checklist.tex}` after the references, using `neurips_2026.sty` with the standard preamble (`inputenc`, `fontenc`, `hyperref`, `booktabs`, `amsmath`); the unfilled checklist runs to 7 pages. Its answer macros `\answerTODO{}` and `\justificationTODO{}` come from the style file and must all be replaced.
