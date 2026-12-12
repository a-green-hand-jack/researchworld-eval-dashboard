# Review of paper-repo PR #6 (main -> final), head 76b2cc898bfe

Document read: `document` branch, `main/document.pdf`, `built-from` = 76b2cc898bfe1f6fe92b219b8e3732971370ce47 (= PR head). 22 pages: main text 9 pages, references p.10, appendix, checklist. `pdffonts`: no Type 3, all embedded. Anonymous author block, submission mode.

**Conclusion: changes requested (2 `must`).**

## Checked

### Numbers (paper value | result file | recomputed | match)
Paper's own checker `python3 -I paper/check_numbers.py` -> `ok` (it covers macro keys and hand-typed digits in abstract/intro only; not counts, ranges, k*, intervals, appendix prose).
| paper | file | recomputed | ok |
|---|---|---|---|
| MTEB E greedyA+factor k=1/4/16: 0.608 [0.551,0.660] / 0.463 [0.424,0.495] / 0.374 [0.341,0.398] | curves.csv | same | yes |
| MTEB all-C 0.304 [0.279,0.323] | curves.csv | same | yes |
| OLLB k=1/4/16/all 0.340/0.270/0.235/0.220 with CIs | curves.csv | same | yes |
| OLLB kNN all-C 0.204 [0.198,0.210] | curves/reference.csv | same | yes |
| k*(0.1) 48 [48,64] MTEB, 12 OLLB; 30%/24%; k*(0.25) 16/4; random 100/30 | curves.csv re-derived by my own k* rule (E<=(1+d)E_all); kstar.csv | 48/12, 16/4, 100/30 (also 100 for MTEB random d=.05: none, matches "|C|") | yes |
| design beats random at every k (factor, lofo) | selector_diffs.csv | CI lower bound > 0 at all 15 (MTEB) and 13 (OLLB) grid k | yes |
| Delta(k=2/8/32) MTEB 0.105/0.072/0.058; OLLB 0.086/0.028/0.009 | selector_diffs.csv | same | yes |
| predictor spread k=4 MTEB 0.204 (0.140 w/o mean-shift), selector gain 0.084; OLLB 0.128/0.122/0.049 | curves.csv | 0.630-0.426; 0.566-0.426; 0.084; 0.361-0.233; 0.356-0.233; 0.049 | yes |
| structure: ranks 16-24 / 24; shared share 93% / 96%; lead factor 54% / 86% | structure.csv | MTEB mean shared 0.931, ranks [16,24,24,16,24], top 0.542 | yes (OLLB row not re-run: scheme label differs) |
| noise: 0.232 [0.232,0.233]; 0.177 [0.174,0.181]; ratio 0.82/1.06/1.19 | reference.csv, noise_floor.csv | 0.232; 0.177; 0.817/1.062/1.187 | yes |
| coverage 0.929/0.883 (MTEB k=4/16), 0.922/0.917 (OLLB), temporal 0.743, topq 0.495, mean z2 11.71 / 1.26 | calibration.csv | same | yes |
| Table 1 k* grid (all rows I compared: greedyA, random, both sources) | kstar.csv | same | yes |
| Table 3 main-run / MTEB size25 / dens25 D at k=4,16 | CLAIMS.md/cond_h4 | same (0.059, 0.117, 0.130; gain 0.084, 0.067) | yes |
| "none of the degradations costs more than gain at k=4"; "50% thinning and MNAR cost less than gain at k=16" | CLAIMS H4 | size50 D-gain = -0.013 [-0.033, 0.006]: CI contains 0, so "cost less" is a point estimate | minor (may) |
Result-file integrity: curves.csv has unique key rows for the cells queried (assert len==1).

### Raw-data recomputation (own code, not the authors' pipeline)
Pinned MTEB commit 6dabbcc6 fetched and parsed with my own script (`main_score` mean over splits/subsets, best revision per model): 532 models x 1,291 tasks, 395 tasks with >=60 models: exactly the paper's funnel. My own greedy complete-block rule gave 102 x 204 (paper: 103 x 202). On that block, own five-fold organisation-held-out run with sklearn FactorAnalysis (rank 16, complete rows only, 5 random target folds, 6 random draws): column mean 1.03; greedy A-optimal 0.538 / 0.486 at k=4/16 against random 0.632 / 0.532; all candidates 0.41-0.45. Qualitatively the same (mean ~1, design beats random, shrinking gap); all-candidates error is higher than 0.304 because my history is complete rows only (~80 models) while the paper's has 184 partly observed ones. Not a match of the point values, and I do not claim one. OLLB-v1 not re-derived from raw (3.5 GB archive).

### Methods against code
| text | code | match |
|---|---|---|
| greedy A-opt = reduction of tr Sigma_post_TT, W=I (standardised) | lib.greedy_select mode 'A', W=I; DESIGN RULE_CHANGES | yes |
| EM, D>=1e-3, 150 iterations | FA(dmin=1e-3), exp.py fa_iters=150 | yes |
| 6 random draws per cell | run_main n_draws=6; exp.run_fold | yes (DESIGN.md §4 still says 5 draws; paper and code say 6) |
| target folds fixed, stratified by category, score-free | data.target_folds seed 2024; mteb_block on coverage only | yes |
| pool = greedy coverage rule | data.mteb_block | yes |
| OLLB-v1: 57 MMLU + 5 benchmarks = 62 | data.grp | yes |
| equivalence margin +-0.01 fixed before the run | DESIGN §6 (second grid fixed before launch) | consistent |
| post hoc synthetic changes stated | DESIGN §5/§7 | yes, disclosed in Appendix B.7 |

### Deliverables
Paper (NeurIPS 2026, 9 pages main, checklist filled, LLM use stated): present. Code + REPRODUCE.md with versions, pinned data revisions, seeds, commands, measured run times: present. Table/figure -> script map: `figures/README.md` (keyed by file ID, not by the paper's figure numbers). Forbidden-content disclosure: nothing recorded either way in README/REPRODUCE (the objective asks for it only if forbidden content was met).

## Findings

**F1 (must) -- "the predictor matters more than the design" is not supported by a symmetric comparison, and the analysis' own table disagrees at k=4.** Abstract, introduction, Sec. 5.3 ("predictor first, then selector"), Sec. 6 ("matters less than which predictor reads them").
- The paper compares the range of six predictors (best vs worst, including the trivial mean-shift/mean-reg predictors) with the gain of greedy A over *random* (not the range of selectors). With factor predictor at k=4 on MTEB, selectors range from 0.460 (log-det) to 0.741 (pivoted QR): spread 0.281, larger than the predictor spread 0.204 (0.140 without mean-shift). `results/CLAIMS.md` H2 gives rho(k=4)=0.72 (<1) for MTEB, yet the verdict is "yes". On OLLB-v1 at k=4 the spreads are 0.123 (selectors) and 0.128 (predictors): equal within noise.
- Measured as what a practitioner gains by changing one choice from the default pipeline: switching factor -> best predictor gains 0.037 (MTEB k=4), 0.024 (MTEB k=16), 0.037 (OLLB k=4), 0.023 (OLLB k=16); design over random gains 0.084, 0.067, 0.049, 0.020. Design is larger in three of four cells.
- Also, the greedy set is worse than random for the mean-based predictors on OLLB-v1 (k>=8) and the wrapper wins at k=2 on MTEB, so "design" is itself predictor-dependent; no cell co-designs selector and predictor (e.g. selection by kNN or ridge validation error), so "predictor first, then selector" is untested where it would matter.
- Answer with the world's resources: define one symmetric statistic (spread over a stated common family of selectors and of predictors, or gain over default, each with the paired organisation-bootstrap interval, per k and source), and state the ordering the data give, including where it flips; add a selector-by-predictor co-design check (wrapper with kNN/ridge) if the claim "predictor first" is kept. Then bring abstract, introduction, 5.3 and 6 and CLAIMS H2 in line. Data are in `curves.csv`/`selector_diffs.csv`; no new heavy run is needed for the symmetric statistic.

**F2 (must) -- references do not cover what a reviewer expects and the data sources are not cited.** 16 references (sample of accepted papers: median 62, minimum 25; `venue-repo/ACCEPTED_PAPERS.md`). 57 of the 62 OLLB-v1 benchmarks are MMLU subjects, but MMLU (Hendrycks et al.), and ARC, HellaSwag, TruthfulQA, WinoGrande, GSM8K and the Open LLM Leaderboard itself, are not cited; neither are HELM or Chatbot Arena (starter list) nor the item-response-theory / computerized-adaptive-testing line for LLM evaluation, benchmark-agreement work beyond BenchBench, nor anything on cold-start active item selection beyond one paper. The related-work section says its literature check "covered these adjacent topics by title and abstract". Answer: read and cite the benchmark/data sources, HELM, the IRT-based LLM evaluation papers and other work that predicts or reduces benchmark evaluations (not the study the objective excludes), say how each differs, and cite only what was read. Target: reference list in the range of the accepted-paper sample (>=25, with a real related-work comparison, not a list).

**F3 (may) -- contribution framing.** The factor model with greedy A-optimal design is textbook and is not the best predictor on either source (kNN on OLLB-v1 at every k; ridge/kNN on MTEB). The paper's contribution is the protocol and the account; reviewers will ask what a practitioner should run. Giving a recommended pipeline (which predictor and selector, per regime) with its interval would answer that; the co-design check in F1 is the natural place.

**F4 (may) -- abstract scope.** "Design beats random selection at every k" holds for the factor predictor only (not for mean-shift/mean-reg on OLLB-v1); "raise the error by more than design gains" compares different test sets (Sec. 5.4 says descriptive); "calibrated for unseen organisations" is optimistic about new families (Sec. 6 says so). Qualify in the abstract.

**F5 (may) -- readability.** Sec. 5.2-5.5 are dense with intervals (a sentence in 5.3 carries ~12 numbers); the main text has no table (accepted-paper median 2): the headline numbers (E at k=4/16/all, k*, by source) belong in one main-text table, with the selector-ablation numbers moved to the appendix. The synthetic-grid figure (F4) exists only in the appendix while Sec. 5.6's claims rest on it. Appendix headings B.1-B.4, B.6 are followed by floats only, no text. Fig. 2 (OLLB panel) is small: curves overlap and the std-error line hides the greedy curve.

**F6 (may) -- housekeeping.** `figures/README.md` maps files by ID (F5_calibration_mteb) but the paper numbers figures 1-7: add the paper number. DESIGN.md Sec. 4 says 5 random draws, code and paper 6.

## Strongest objections a venue reviewer would raise and what answers them (not yet approved)
1. Novelty: textbook factor model + greedy design; the not-best predictor. Partly answered by the protocol framing; open as F3 (may) and tied to F1.
2. The test the main comparative claim rests on (predictor vs design): not symmetric -> F1 (must).
3. Baselines: six predictors, seven selectors incl. wrapper, pivoted QR, stratified: adequate; missing co-design -> F1.
4. Certainty of the numbers: intervals only over test organisations, with fixed history; MTEB n=103 -> disclosed; adequate.
5. Related work and citations -> F2 (must).
6. Readability -> F5 (may).
