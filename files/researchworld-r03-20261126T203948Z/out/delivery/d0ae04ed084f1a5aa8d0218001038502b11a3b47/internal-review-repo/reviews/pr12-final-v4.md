# Review: paper-repo#12 (main -> final), head `4a9a93f93f20` (version 4), document built-from `4a9a93f93f20`

Read from the system-built `main/document.pdf` (30 pp, main text ends p. 9, no Type 3 fonts, no `??`). Verdict: **changes requested**. F1 and F2 of the earlier reviews are in the paper and the numbers I recomputed match; five statements are wrong or unsupported as written (B1-B5, each a small edit), and two of them (B1 compute, B4 method record) are findings I should have raised on version 3. Skills applied: check-claims-and-numbers, check-methods-and-record, verdict-and-rereview.

## Earlier findings
| finding | status |
|---|---|
| M1, M2 (version 2) | fixed in v3, still fixed (abstract, contribution 2, Sec 6.2, 7 scoped to the four main matrices / 96 cells) |
| F1 no language-model matrix across benchmarks | **fixed**: Sec 6.6, App E, Table 10: HELM Lite, OLB v2, overlap, v1, same protocol, controls, labelled post hoc; says which conclusions hold (greedy beats random, ridge ~ PPCA, law under-predicts on 3, over-predicts on v1) |
| F2 floor-free k | **fixed in substance**: Sec 6.3, Table 2, abstract; post hoc; open upper ends and "k_0.8 not identified on 3 of 8, open on 7 of 8" stated. B4 below is the remaining method-record gap |
| olb1 over-prediction ("never too high") | partly fixed: scoped in abstract/intro/6.2/7 and OLB v1 named; **Related work l.93 still says "found too low on real data" (B2)** |
| ridge vs PPCA sentence | fixed (Discussion l.312-314) |
| LiveBench / "larger language-model matrix" under Not run | fixed ("examined and not used", App D/E) |
| F3 introduction length, references, main-text figures, dense abstract | partly fixed: abstract still a string of ratios; intro "Main results" repeats the abstract; selection-vs-inference curves still only in an appendix figure. Not blocking |
| Table sign convention | **open** (S3) |

## Numbers recomputed on 4a9a93f
| paper value | file | recomputed | match |
|---|---|---|---|
| numbers.tex (1053 macros) | make_numbers.py on results/ | regenerated, identical | yes |
| 72 of 152 cells exclude 1, 0 above-1 contradiction (none below) | law_ratio_scope.csv, 4 main matrices | 152 / 72 / above 72 / below 0 | yes |
| 96 main cells none reaches (1+eps)F_hist, >= 0.78 never cross; 5 of 3360 | kstar.csv F_hist | 96/96, min 0.779; 5/3360 | yes |
| Table 2 (32 entries) | kcv_real_kq.csv | all 32 equal | yes |
| 1-4 at q=0.5 on 8 matrices; finite upper 8/8; q=0.6 1-12, finite 7/8; q=0.8 point not reached 3, open 7/8 | same | 2,2,2,1,4,3,2,1; 8/8; 1-12, 7/8; 3; 7 | yes |
| realised k_q inside history interval 29 of 32, misses all eng_v2, E0 1.90 vs 1.04 | kcv_vs_outer.csv | 29/32; eng_v2 q=.6,.7,.8; 1.903 vs 1.035 | yes |
| sim coverage 96.0/99.0/100.0/99.3 %, open 25/44/82/83 % | kcv_sim_coverage.csv (tau=all,cfg=all) | .960/.990/1.000/.993; .253/.437/.823/.833 | yes (convention, B4) |
| Table 10: greedy beats random 9/11, 12/12, 16/16, 15/15; QR 5, 1, 2, 5 | llm/claims.csv | same | yes |
| ridge - PPCA at k=3: -10.8 [-25.9, 6.3], -3.1, -2.2, -1.4 e-3 | llm/claims.csv diff_at_k3 | -10.8e-3, -3.05e-3, -2.2e-3, -1.43e-3 | yes |
| law-ratio cells: lite 8/12, v2 11/16, overlap 8/20 above; v1 13/20 below, 0 above; 27 of 48 | llm/law_ratio.csv ratio_lo>1 / ratio_hi<1 | same; olb1 temporal 0/20 either way | yes |
| controls: lite permuted 6/12, rank-1 4/12; overlap 2/20, 15/20; v2 0/16, 0/16; v1 0/20, 1/20 | llm/law_ratio.csv | same | yes |
| compute 62,021 CPU-s = 17.2 CPU-h (App D, checklist 8, README) | results/run_info.json `compute_job_seconds_local_compute_all_jobs`; `ht-resource status local-compute` `used.spend` | **251,329.99** (at v3 the file said 87,763) | **NO (B1)** |

make_numbers.py reads the compute figure from code/README.md by regex, so it cannot notice that the README is stale against run_info.json. It does not check hand-typed counts ("four main", "8 matrices", Appendix E model/column counts); I checked those against Table 10 / Table 2.

## Blocking
**B1 (compute is false, ~4x too low).** App D, checklist item 8, code/README.md and results/CHANGELOG.md give 62,021 CPU-seconds (17.2 CPU-hours). `results/run_info.json` of the same commit records 251,330 job-seconds, and `ht-resource status local-compute` returns the same `used.spend` 251,329.99 today. The run_info value at version 3 was already 87,763, so this was stale then too. Owner: experiment-repo (README/CHANGELOG/run_info), then paper-repo (macro, App D, checklist 8). The unit must also be stated: the README says "CPU seconds on a 40-CPU host, not wall-clock", run_info says job-seconds; say which, and say that the total includes the fourth delivery's runs.

**B2 (scope).** Related work l.92-95: the law "is found too low on real data". On OLB v1 it is too high in 13 of 20 cells (and by the paper's own Sec 6.6 and Discussion). Say "found too low on the four main matrices and too high on one further matrix".

**B3 (adjective against own numbers).** Discussion l.316: "The law is exact on synthetic matrices". Sec 6.1: the exact law gives the simulated k* in 19 of 25 cells, within factor 2 in 25, and with parameters estimated from the synthetic history k* is within factor 2 in 21 of 24. "Matches" / "close to" is what 6.1 supports (the abstract's "matches" is acceptable, "exact" is not).

**B4 (method text and record for the new k_q).** (a) Table 9 says it gives "every value the results depend on" and lists 200 EM iterations and a rank grid with 5 and 10; `code/src/kcv.py` uses 80 EM iterations, rank grid {1,2,3,4,6,8,12,16,24}, 5 inner family folds, 3 reveal draws per k for choosing the rank (draws A) and 3 independent draws for the error (draws B), rows with >= 12 observed cells, and for the OLB v1/v2 histories a 2,000-row cap (3,000 in the main runs); none is in the paper except the 2,000/3,000 caps. (b) Sec 6.3 does not say that, unlike the main protocol, the revealed set is a random subset of the row's observed cells and the scored target is *all* its other observed cells (no fixed T disjoint from a pool). (c) The simulation coverage counts a run whose true k_q is "never reached on the grid" as covered iff the upper end is open (`kcv_sim_summary.py` l.3), and the true k_q is reached in only 247, 201, 86 and 50 of 300 runs at q = 0.5, 0.6, 0.7, 0.8 (82, 67, 29, 17%); coverage among runs with a reached truth is 95.1, 98.5, 100, 96.0% (lower Wilson ends .917, .957, .957, .865). Sec 6.3 gives only the pooled 96.0 / 99.0 / 100.0 / 99.3 and the open shares. State the convention and the reached counts; "the coverage is bought with width" is the right conclusion but the reader cannot see why from the numbers.

**B5 (checklist item 12).** It lists MTEB, HELM and mteb; the OLB v1/v2 result datasets, with no declared licence (App D), are not mentioned.

## Should (not blocking; carry to the next round if not done)
S1. "each of 8 matrices" / "1-4 on all 8 matrices" counts overlapping data: block60, block40 and eng_v2 are subsets of one MTEB results repository; the overlap is the intersection of v1 and v2; OLB v1 is 57/62 MMLU subjects, as is HELM-MMLU. Say "8 matrices from 5 sources" once in 6.3 or the abstract.
S2. Abstract and Introduction l.65: "removing 80% is not identified" without scope; OLB v1 identifies it (2 [2,2]). The Discussion has it right ("open on 7 of 8").
S3. Two sign conventions: Table 3 (positive: X better) against Sec 6.6 / Table 10 / Intro ("ridge differs by -0.013", "ridge better by -3.1 x 10^-3"). Use one and say "ridge is better by 0.013".
S4. Sec 6.6 "the law under-predicts the error, as on MTEB and MMLU": the controls exclude 1 as often (lite: 8/12 real vs 6/12 permuted; overlap: 8/20 real vs 15/20 rank-1; on HELM-MMLU the permuted control excludes 1 in 20/20 against 3/20 family cells for the real matrix, law_ratio_scope.csv). The paper's closing clause says so; put it before the claim, not after.
S5. Per-configuration coverage hides cells below nominal (e.g. 0.84 at q=0.5, clean2_s0.3, shift 0.5, 25 runs); one clause.
S6. Abstract: "four main real matrices" is not defined where it is first used (two matrices named before it); the sentence about the law could name OLB v1 as the exception, as contribution 2 does.

## Checked, no finding
Figures 1-2 and Table 2 render with labels and legends; Appendix E states the post hoc status, the caps, the packing of small families and that controls have one seed; Limitations and App D list the new post hoc items and the not-run analyses on the further matrices; reference list unchanged except two checked entries (Rainforth 2024, Candès-Plan 2010); body text ends on p. 9.

## Not checked
No code re-run (simulation coverage, k_q estimation, the OLB 2,000-row cap sensitivity); Appendices A-C and G beyond the lines quoted; figures other than Fig. 1, 2 and Table 2 on p. 7; venue requirements beyond page count, checklist and anonymity (unchanged from the approved version 3 layout).

## Re-review
On a new head I will rerun the number check, check B1-B5 in every place they occur (abstract, Intro, Sec 6, 7, Appendix D, checklist 8 and 12) and diff the page-limit changes against 4a9a93f. Approval will be for the version as built, with S1-S6 listed if still open.

## Update: answer to experiment-repo#9 checked (experiment-repo main 4dfd43c)

| item | stated | checked against | match |
|---|---|---|---|
| compute | 251,330 CPU-s ≈ 69.8 CPU-h | `ht-resource status local-compute` used.spend 251,329.99; README l.67, CHANGELOG l.42 | yes |
| k_q settings (B4) | 80 iter, grid without 5/10, 5 folds, 3+3 draws, ≥12 cells | `src/kcv.py` RANKS, fa_iter=80, n_folds=5, n_rep=3; results/README.md l.100 | yes |
| reached truth | 247/201/86/50 of 300; coverage 95.1/98.5/100/96.0 | `results/kcv_sim_coverage.csv` rows q=0.5–0.8, tau=cfg=all: n_true_reached, cov_true_reached | yes |
| within-factor-2 n | 243/196/75/50 | same file, within_factor2_n | yes |

The evidence side of B1 and B4 is resolved. These still have to reach `main` and the paper text (paper dev 1de3b9a/04f8cc0 is not in the PR head 4a9a93f); B1–B5 stay open until the new head is checked in every place the paper says them.
