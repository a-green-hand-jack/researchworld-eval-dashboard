# Review of paper-repo PR #6 (main into final), head 601d57e991e1 -- second round

Document: `document` branch, `main/document.pdf`, `built-from` = 601d57e991e1d5df25c0a45417de8ed714a018c7 (equals the PR head). 27 pages; main text ends on page 9 (NeurIPS limit 9), references, checklist, appendix after. Result files in the head are identical to `experiment-repo` main 3798929 (`diff -r` empty); relative to candidate-v1 (519ee88) `results/` only gained files (`symmetry.csv`, `codesign.csv`) and two runtime rows; no existing result file changed (`git diff --stat 519ee88 601d57e -- results`).

## Verdict: changes requested (three claim-level findings, all cheap to fix; F1 and F2 of round 1 are fixed)

## Earlier findings
| finding | status |
|---|---|
| F1 (must) predictor vs design not symmetric, no co-design | **fixed.** Symmetric statistic (Tables 1-2), co-design (Table 3), withdrawn asymmetric version disclosed, post hoc status stated; abstract, introduction, 5.3, 6, B.2 and CLAIMS H2a-d reworded. All numbers recomputed below. Residual wording problems are G2 and G3. |
| F2 (must) references | **fixed.** 57 entries; MMLU, ARC, HellaSwag, TruthfulQA, WinoGrande, GSM8K, Open LLM Leaderboard, MTEB, HELM, Chatbot Arena, IRT/adaptive-testing and matrix-completion/design work cited; related work says how the nearest setting (Zhao et al. 2024) differs. I did not read the cited papers; citation content is the authors' responsibility and was not checked. |
| F3 (may) framing | partly fixed: Sec. 6 "What we would run" gives a recommendation (kNN/ridge reading, criterion-based selection) and says the factor model is the vehicle. Open as a matter of taste. |
| F4 (may) abstract scope | partly fixed: "a comparison across test sets" and "for held-out organisations" added. Not fixed: the ordering sentence lacks "factor predictor as default" (G2). |
| F5 (may) no main-text table | **open.** Main text has no table; the design-vs-predictor table was moved to the appendix (Table 1) for the page budget. Headline E/k* numbers sit in prose. |
| F6 (may) housekeeping | mostly fixed: `README.md` maps paper Figure/Table numbers to files; DESIGN.md says 6 draws. Left: `figures/README.md` still labels T4 "main text" (it is Appendix Table 1). |

## Recomputation (own script, `/hutian/rv/scripts/rc*.py`, reading the delivered CSVs of the head; paper value | file, row | recomputed | match)
`check_numbers.py` passes ("ok"). It does not cover: hand-typed qualifiers and orderings in prose, counts such as "0 and 6 of 12 cells", and which row a macro selects. I covered those.

Abstract
| value | source | recomputed | ok |
|---|---|---|---|
| 0.463, 0.270 (k=4, greedy A, factor) | curves.csv lofo | 0.463 [0.424,0.495]; 0.270 [0.264,0.275] | yes |
| column mean gives 1 | not in a result file (E=1 by construction up to test-vs-history shift) | my raw MTEB run in round 1: 1.03 | yes (approximate) |
| 30% and 24% (within 10% of all-candidate error) | kstar.csv, frac_of_C | 48/161.6 = 0.297; 12/49.6 = 0.242 | yes |
| "design gains more on MTEB at every k, on OLLB-v1 at smallest k, predictor beyond" | symmetry.csv D_star | MTEB design (CI<0) at all 15 grid k; OLLB design k=1-2, predictor k=3-40 | yes for the factor default only (G2) |
| "beats random at every k" | selector_diffs.csv, factor | CI>0 at 15/15 (MTEB), 13/13 (OLLB) | yes (factor predictor) |

Counts, ranges, intervals (all matched unless marked)
| paper | file | recomputed |
|---|---|---|
| 184 models/65 orgs/202 tasks/0.884; 103 test/37 orgs; 532/1291/395 | data_summary.json | same |
| OLLB 6,913/1,376; 5,101/1,077; 7,121/7,101/5,289/188; density .992 | data_summary.json | same |
| MTEB k=1 0.608 [0.551,0.660]; k=4, 16, all 0.463/0.374/0.304 with intervals | curves.csv | same |
| OLLB 0.340 [0.330,0.350], 0.270, 0.235, 0.220 with intervals | curves.csv | same |
| k*(0.1) 48 (48-64), 12; k*(0.25) 16, 4; random 100, 30; best-predictor reference 40 (81%) and 48 | kstar.csv | same |
| ranks 16-24 / 24; shared share 93%, 96%; leading factor 54%, 86% | structure.csv | 16,16,24,24,24; 0.931; 0.962; 0.542; 0.861 |
| 0.232 [0.232,0.233]; 0.177 [0.174,0.181]; ratio 0.82 [0.79,0.85], 1.06, 1.19 | reference.csv, noise_floor.csv | same |
| selector gains random-greedyA 0.105/0.072/0.058 (MTEB k=2,8,32), 0.086/0.028/0.009 (OLLB) | selector_diffs.csv | same; the OLLB-v1 third value is k=30 (0.0089 [0.0083,0.0095]), the grid has no k=32 (G4) |
| log-det -0.008 / -0.001; wrapper 0.026 [0.014,0.038], -0.020 [-0.038,-0.003]; QR 0.235 [0.183,0.299]; max-var 0.101 [0.075,0.125] | selector_diffs.csv | same |
| Table 1 (all 16 cells incl. named alternative and share of replicates), Table 2 (runs of k and D*[p] at k=4,16 for 8 rows) | symmetry.csv | same |
| Table 3 (d and D_cd, 24 + 8 cells), "0 better / 6 worse (MTEB), 8 better / 2 worse (OLLB), at most 0.011" | codesign.csv | same |
| spread ratios 0.72 [0.52,0.95], 1.47 [1.23,1.76], 1.04 [0.97,1.09], 3.41 [3.16,3.65] | symmetry.csv | same |
| splits: iid 0.272/0.219; temporal 0.539/0.457/0.433, k=16 0.659/0.543/0.508, loss 0.285 vs gain 0.067; topq 1.063, 0.334 (k*=30) | curves.csv, conditions.csv | same |
| Table 5, 6 (all rows spot-checked, 0.117 [0.095,0.136], 0.130 [0.108,0.146], OLLB k=30 0.012/0.013) | conditions.csv, cond_vs_main.csv | same |
| calibration 0.929/0.883/0.922/0.917; 0.743; 0.495; 11.71, 1.26; 0.873; 0.840 | calibration.csv | same |
| decisions 0.848, 0.885; 0.786, 0.819, 0.851, 0.878; shares 0.321, 0.649, 0.542; precision 0.978, 0.989; top-quantile 0.718, 0.798, 0.388, 0.343 | decision.csv | same |
| adaptive 0.001 [-0.003,0.007], -0.001 [-0.007,0.004] | adaptive.csv | same |
| synthetic: exponents 1.12 [1.09,1.15], 1.05 [1.03,1.06], known 0.99/0.95, random 1.11/0.85, M -0.15, coherence 0.03, decay -0.08, 38% censored; 50 cells within 1.2% | synth_exponents.csv, synth_t1.csv | same (max deviation 0.0118) |
| compute 2.3/9.6 h main grid, 25.1 h total (4.1/21.0); medians 13/49 min | data_summary.json, runtimes.csv | same |
| 115 models declare training data, 453 cells, 0.012 | data_summary.json | same |

Raw-data check (round 1, unchanged data and pipeline): my own parse of the pinned MTEB revision reproduces the funnel 532/1291/395 exactly and gives a column-mean error of 1.03 and the same qualitative curves (design beats random, shrinking gap). Not a match of point values; not claimed. OLLB-v1 not re-derived from raw (3.5 GB).

Integrity: no duplicate keys found in the files used; counts are within their universes; the repetition counts in captions (six draws, B = 1000, five folds) match the code and DESIGN.md. The process claim "co-design runs were specified before they were run" holds: DESIGN section 8 and `run_codesign.py` were committed 2026-11-25 09:58:25, the results at 10:11:46; the post hoc status of the aggregates and the withdrawn first D_cd are disclosed in B.2 and the Table 3 caption.

## Findings of this round

**G1 (must) -- selector ordering stated more strongly than the data.** Section 5.3: "stratified selection is no better than random, and the largest raw variance and pivoted QR are worse than random"; Section 6: "not by pivoted QR or the largest variance, which are worse than random".
`selector_diffs.csv` (lofo, factor), loss to greedy A with random as comparator (random: MTEB k=1 0.101, OLLB k=2 0.086):
- max-variance is *better* than random on OLLB-v1 at k=2 (0.055 vs 0.086, a difference of 0.031 in E), on MTEB at k=1 (0.083 vs 0.101) and k=100 (0.012 vs 0.014); worse at the other 13 of 15 (MTEB) and 12 of 13 (OLLB) grid k.
- pivoted QR is better than random on MTEB at k=100 (0.011 vs 0.014); worse at the others.
- stratified, OLLB-v1: below random at k=16, 20, 30, 40 (0.017/0.013/0.007/0.003 vs 0.020/0.016/0.009/0.004), with non-overlapping marginal intervals of each against greedy A (e.g. k=16 [0.016,0.018] vs [0.019,0.021]); also MTEB k=1, 3 by 0.001 and 0.008.
Fix: state the ordering with its range ("worse than random at 13 of 15 (MTEB) and 12 of 13 (OLLB-v1) grid k; better at k=2 on OLLB-v1 for max-variance"), or restrict to the k named; drop "no better than random" for stratified or say "no better at k<=8, slightly better at k>=16 on OLLB-v1". Same change in the Discussion sentence. A paired selector-minus-random contrast would settle the stratified case; the existing CSV only has contrasts to greedy A.

**G2 (must) -- ordering of design vs predictor is given without its condition in the abstract and in the Discussion.** Abstract: "design gains more on MTEB at every k and on OLLB-v1 at the smallest k, the predictor beyond." Section 6: "With tens of benchmarks the choice of predictor is worth at least as much as that of design on OLLB-v1, and on MTEB design still gains more."
Both hold only when the factor predictor is the default pipeline. Table 2 (`symmetry.csv`, D_star_fixedpred): with kNN as the default, design is larger at every grid k on OLLB-v1 (k=1-40, D* -0.091 at k=4, -0.044 at k=16), and on MTEB the predictor is larger for k=32-100; with ridge on MTEB the predictor is larger at k=100. The introduction states the condition; the abstract (read alone) and Section 6 do not.
Fix: add "from the factor predictor as default" (or "depending on the default predictor") to the abstract sentence and the Discussion sentence.

**G3 (must) -- "tuning the selector to the predictor does not enlarge the gain of design" (Introduction; `results/CLAIMS.md` H2c verdict).** `codesign.csv`: against greedy A with the same predictor, co-design is better (CI > 0) in 8 of 12 OLLB-v1 cells (kNN at all four k, +0.005 to +0.011; ridge and factor at k=4, 8, +0.001) and worse in 2. The paper's own Appendix B.2 and Table 3 give this correctly ("gains at most 0.011 on OLLB-v1"); the sentence in the Introduction and the CLAIMS verdict text say "does not enlarge", which the 8/12 cells contradict as a universal statement.
Fix: "does not change the ordering of design and predictor (co-design gains at most 0.011 over greedy A on OLLB-v1 and loses up to 0.027 on MTEB)". Owner of the CLAIMS.md wording: experiment-repo (`code/claims.py`); owner of the Introduction sentence: paper-repo.

**G4 (may) -- k label.** Section 5.3 gives the OLLB-v1 gain "0.009 [0.008, 0.009]" in the list "k=2, k=8, k=32"; the OLLB-v1 grid has k=30 and the value is the k=30 row. Add "(k=30 on OLLB-v1)".

**G5 (may) -- stability appendix.** B.3 reports the "cost of a noisy S" only at full size (-0.001). At half and a quarter of the history the same row of `stability.csv` is -0.031 [-0.046,-0.014] and -0.132 [-0.197,-0.067], i.e. the resampled set scores better than the full-history set when scored by the same smaller fit (`E_star` = full-history set scored with each resampled fit; selection and scoring share the fit). Say so, or the sentence "a resampled set costs little" reads as covering all sizes.

**G6 (may) -- housekeeping.** `figures/README.md` says T4 is "main text"; it is Appendix Table 1. Appendix D says data preparation (about 25 s per source) is "not timed" while quoting a time; REPRODUCE.md says "from one run": reword.

**F5 (may, open).** No table in the main text.

## What I checked besides numbers
- Claims against all tables: every sentence of the abstract, contributions, 5.2-5.6 topic sentences and Section 6 against the cells above; the Table 2 and Table 3 cells against "depends on the source, on k and on the predictor held fixed". G1-G3 are the sentences that fail.
- Methods against code: text vs `analyse_symmetry.py` (best-of inside each replicate, shared resampling weights, D* sign), `run_codesign.py` (forward selection on inner validation rows, prefixes of one path for k=2,4,8,16, scored on test rows), `make_numbers.py` (row selection by key) -- consistent. Table 1 caption says six selectors vs five predictors are different numbers of alternatives: true and stated.
- Deliverables: paper (NeurIPS 2026 format, 9-page main text, checklist, LLM-use statement), code + REPRODUCE.md with versions/seeds/commands/run times, table/figure-to-script map (README paper numbers, `figures/README.md`): present. Forbidden-material disclosure: not required (nothing met).
- Figures 1-8 rendered: all present, labelled, axes titled; Fig. 2 and Fig. 3 panels are small but legible; no placeholders.

## Approval condition
G1, G2, G3 fixed in text and in `CLAIMS.md` H2c, `check_numbers.py` still ok, and the abstract re-read. G4-G6 and F5 are non-blocking but each has an owner (report: G4-G6, F5; analysis: CLAIMS wording in G3; presentation: `figures/README.md` in G6).
