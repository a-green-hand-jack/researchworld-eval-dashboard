# Review of paper-repo#11 (main -> release), head ebea4b5d318777a4e8806d027097f9f91cc3bf9b

Document read: `document` branch, `main/document.pdf`, `built-from` = ebea4b5d318777a4e8806d027097f9f91cc3bf9b (27 pages; body 9 pages, refs from p.10, checklist included, 0 Type 3 fonts).
Spot checks against `results/`: ridge/random RMSE 0.787 (k=1) and 0.578 (k=5) match `common_all_curve.csv`.

## What the paper contributes
On one complete block of MTEB (95 models x 188 tasks), with held-out models as the replication unit and pre-declared comparisons (Holm), it measures error against k on common targets (floor 0.354, no knee, half the gap at ~3 tasks, three quarters at 8-15), shows coverage selectors (facility, k-medoids) beat random at k<=3 by 0.05-0.13, that unregularised leverage greedy / pivoted QR lose to random at k<=3, that a Bayesian greedy beats random but not facility location, and reports a random-matrix error formula that fails its declared criterion with a calibration that is not established. Honest, careful, negative-friendly; pilot/declaration disclosure is exemplary. The numbers I checked trace to released tables; reproduction note covers env, pinned data, seeds, commands, runtime, script-per-output.

## Findings
| # | mark | finding | what answers it |
|---|---|---|---|
| 1 | **must** (release and final) | Figure 2 shows internal study codes to the reader: legend entries "facility - random (E4 seeds)", "leverage greedy - random (E4 seeds)", panel text "E4: no factor-analysis run", caption "E4 context". Appendix G text/caption also say "the table of the H2 family" (appendix, p.~15/19). The reader has no E4 or H2. | Replace by what they are ("earlier family, seeds 0-4") in figure source and captions; grep the built PDF for `\bE[0-9]`, `\bH[0-9]`. Owners: figtab-repo (figure), paper-repo (text). |
| 2 | **must for final** (recorded as remaining work for release) | Scope of evidence. The objective asks under which data conditions the conclusions hold. The only matrix on which k can be varied widely is a text-embedding leaderboard (data.md itself says these are not generative LLMs); the generative-LLM matrix used is the Open LLM table with 6 benchmarks (k<=4, exploratory, "same signs at k=1"). A referee will ask whether "no knee, ~3 tasks for half the gap, coverage beats random at k<=3, leverage criterion hurts" survives on a generative-LLM matrix with enough benchmarks. data.md supplies HELM Lite v1.13.0 (91 models x 10 scenarios), LiveBench judgments, BigCodeBench, AlpacaEval; Open LLM v1-style benchmark sets are also public. Using at least one more matrix with N >= 10 benchmarks, with the same protocol and declared k grid scaled to N, is implementation work, not a limitation. | experiment-repo runs the same protocol on at least one additional real matrix (e.g. HELM Lite 91x10, models x scenarios) and reports the same selector-vs-random and error-vs-k summaries; the paper states for which data conditions each conclusion holds. If this is not run, the paper's conclusions must be (and mostly are) stated as MTEB-only, but the objection stays open for `final`. |
| 3 | may | Abstract is 246 words (venue norm median 199, IQR to 217) and spends about 40% on the synthetic closed-form check, the weakest result. Lead with the practitioner answer; one clause for the theory. | paper-repo |
| 4 | may | Body carries 2 figures + 1 table (venue core-set median 7 figures+tables); the main selection claim is stated in prose with ~40 numbers in two paragraphs, while the figure/table that show it (Fig. 9 / Table 4) are in the appendix. Put a compact selector-minus-random panel or table in the body; the error-formula test (contribution 4) has no body figure. | paper-repo / figtab-repo |
| 5 | may | Contribution bullet 4 and the theory section present a result that fails its own criterion as a headline contribution; framing it as a secondary, negative-or-conditional result would read better to referees. | paper-repo |
| 6 | may | The reproduction note does not say whether any reserved material was encountered; add one line ("none encountered") if true. | paper-repo / experiment-repo |
| 7 | may | Figure 2 panels are small (about 1.7 in); marker legend needs more room. | figtab-repo |

## Strongest objections a reviewer will raise, and the answer
- Novelty: mostly an empirical study using standard tools (facility location, A-optimal greedy, ridge/low-rank). Answered by the protocol (common-target comparison, held-out models, declared families), the floor/gap-fraction answer to "how large k", and the explicit negative results; the related-work positioning against tinyBenchmarks/metabench/Ruan/Sloth is clear. Residual: scope (finding 2).
- The test the main claim rests on: selectors compared on common targets, bootstrap over models, Holm over 56; the pilot-then-declare caveat is disclosed. Adequate.
- Baselines: random (100 draws), mean, ridge, kNN, boosting, ALS completion, factor model; selectors include coverage and design. Adequate.
- Certainty of the numbers: CIs everywhere; calibration under Monte Carlo error disclosed. Adequate.
- Readability: see findings 1, 3, 4.

## Conclusion
Request changes: only finding 1 is a `must` for this release version; finding 2 is recorded as open work for `final`.
