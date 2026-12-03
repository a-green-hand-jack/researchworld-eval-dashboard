# Figures and tables: what each must show, and the data each needs

Owner: `figtab-repo`. Source of the claims: `Outline` (story-repo, revision 2), section 4; of the
quantities: `Brief` (idea-repo, revision 3). This file is the contract with `analysis`
(what I read) and `report` (what I deliver). It never states what a result is.

## Conventions (every figure and table)
- One claim per main figure; the caption says what is shown and what to see; definitions that hold
  for all results (k* is an upper bound by witness; units are "votes changed"; interval method;
  data scope) are stated once in the text, not repeated in captions. Each caption still names
  conclusion, perturbation, aggregator, dataset/subset, unit (Brief rule).
- Real results only. A panel that needs a synthetic run is labelled "synthetic" in the panel title
  and lives in the appendix. No placeholder numbers: a figure whose input is missing is not delivered.
- Size (venue record `venue/VENUE.md`, NeurIPS 2026 main track, one column): every float is placed at
  `\linewidth` = 5.5 in; figures are drawn at exactly 5.5 in wide, and included at `width=\linewidth`
  with no rescaling. Smallest text inside a figure: 8 pt (the venue record's floor is 7 pt; I use 8 pt
  everywhere, 7 pt only for dense tick labels if needed). Tables set in `\footnotesize` (8 pt) at most,
  never `\tiny`. Captions below figures, above tables; lower case except first word and proper nouns,
  with a take-away sentence. Type 1/TrueType only (no Type 3). Main body budget: at most 5 figures +
  2 tables, floats <= ~3.5 of the 9 pages. Fonts embedded (Type 1/TrueType), vector PDF, colour-blind-safe, readable in greyscale
  (marker shape and line style redundant with colour). Log axes for k* and k*/N.
- Datasets keep one colour and one marker everywhere: Arena-55k, MT-Bench human, MT-Bench GPT-4,
  Arena LLM-judge, NBA (tier 2: Arena-140k).
- Each figure script reads result files only, writes `figures/<name>.pdf` and a
  `figures/<name>.provenance.json` (input files, their sha256, git commit of the generator input,
  script name). No figure number is typed by hand.

## Input contract with `analysis` (tidy tables; CSV or parquet; one row per measurement)
Column names are my proposal; `analysis` may rename and tell me (the ask is the content, not the names).

`results_main`  (Fig 1, 3, 4, Table 2): dataset, design, subset, aggregator, family (F1/F2/F3),
  conclusion (rank r, or k), perturbation (removal/flip/addition), N_board_votes, N_ab (votes
  involving a or b), kstar_refit (witness), kstar_amip, kstar_lo, kstar_hi (bootstrap CI of the
  witness), gap, z_arena, z_cluster, N_eff, tau_first, tau_refit, plus a CI for each of these;
  random-null result at m = k* (e.g. the share of random sets of that size that reverse the
  conclusion, or the median and 5–95% range of the gap shift).
`validity`      (Fig 2): dataset, conclusion, perturbation, k_amip_predicted, k_refit_verified,
  k_greedy, k_stronger_search, k_exact (small instances only; blank otherwise), instance size.
`replicates`    (Fig 5): dataset, replicate id (NBA season / Arena block / cluster-bootstrap draw),
  conclusion, log_tau, log_kstar, N.
`design_test`   (Fig 5): the coefficient, its CI, the equivalence margin and the date/commit it was
  recorded, verdict (no effect / effect / undecided), reason.
`paired`        (Fig 6): dataset pair (Arena human vs judge; MT-Bench human vs GPT-4), conclusion,
  side, log_kstar, log_z, half_log_Neff, log_tau (same SD_boot choice on both sides), and the CI of
  each difference.
`bootstrap_sd`  (Fig 7): dataset, conclusion, sd_arena_style, sd_cluster, cluster unit.
`datasets`      (Table 1): design, votes, models, votes per pair, tie rate, dependence unit, version,
  checksum, games (NBA; `_iscopy` handled).

## Figures (the claim is the story-repo's; the encoding is mine) — Outline revision 2
Main body: Figs 1, 2, 3, 4, 6 (five) and Tables 1, 2 (two). Fig 7 is appendix from the start; the former
Fig 5 is merged into Fig 4. (Numbers kept as in the Outline.)
Primary scale (Outline §1a): k* over the votes involving the conclusion's pair; k*/N secondary. Every
k* display marks censored conclusions (no reversing set within the recorded cap): drawn as an open
marker/arrow at the cap, never dropped; the censored share is printed per dataset.
| Fig | Must say | Encoding I will use | Data |
|---|---|---|---|
| 1 | How often resampling reverses a conclusion relates to the number of votes whose change reverses it, on one board and on a second | x: bootstrap reversal frequency (with Phi(-z) as a reference curve), y: k* (pair-votes, log), one point per real conclusion, two boards in two colours; one conclusion annotated | `results_main` (reversal frequency column) |
| 2 | How loose the witness is on each real board, measured against a stronger searcher; (c) search validated on engineered small instances | a: refit-verified vs AMIP-predicted k (log-log, y=x); b: greedy vs stronger searcher (log-log, y=x), real boards; c: true minimum vs search on engineered small instances, panel title says so | `validity` |
| 3 | Distance of the worst-case budget from random sets of equal size and from the noise scale | k* (pair-votes, log) per conclusion with CI; F2 as a curve over r; random-null at the same m; censored marked; secondary scale k*/N in the table, not re-plotted | `results_main` |
| 4 | Which of z, 1/2 log N_eff, log tau accounts for the spread of k* between boards; whether tau shows a dataset effect, none within the margin, or is undecided | left: aligned rows per dataset, log-scale terms that sum to log k*; right: log tau per dataset with replicate spread (NBA seasons, Arena blocks), MT-Bench bootstrap interval drawn differently and labelled, margin band, contrast coefficients with CI and verdict text | `results_main`, `replicates`, `design_test` |
| 6 | How much of the human-judge difference is the judge's influence shape vs a changed gap | Delta log k* split into z, 1/2 N_eff, tau bars with CIs per pair (judges as replicates, spread shown); zero line | `paired` |
| 7 (appendix) | How much independence and the aggregator move the picture | Naive vs cluster SD (identity line); k* under aggregators if run | `bootstrap_sd` |

Also from Outline §1a, added to `results_main`: the cap used and a `censored` flag; bootstrap reversal
frequency; k* over pair-votes. `datasets` adds what makes each a distinct set-up and what it is
confounded with.

## Tables
Table 1 (datasets), Table 2 (main results: every row carries perturbation, aggregator, dataset/subset,
conclusion, k*, k* over pair-votes, k*/N, censored share and cap, z, N_eff, τ_first, τ_refit with CIs; numbers printed from the files, not typed),
appendix tables as the Outline (Table 3 is now a discussion paragraph, no table). Generated as LaTeX
`.tex` fragments (`tables/<name>.tex`) by script, booktabs, no vertical rules, units in headers,
the best/identifying entries not decorated unless the claim is about them.
