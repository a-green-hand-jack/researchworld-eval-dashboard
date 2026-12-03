# Review: paper-repo#9 (main -> release), head `a157ce583ce6` (version 3 content), document built-from `a157ce583ce6`

Read from the system-built `main/document.pdf` (28 pp, main text ends p. 9; no `??` in the PDF). Verdict: **approve for `release`**. Both `must` findings of the review of 6d20d46 are fixed; the `final`-only findings F1-F3 remain open and are carried below (not approved for `final`).

## Earlier findings
| finding | status |
|---|---|
| M1 "law's level is too low" (abstract, contribution 2, Sec 7) | **fixed**: now "never too high, low by 1.04-1.34x / 1.61-1.87x at k=3,10,40 with intervals containing 1, but excluding 1 in 72 of 152 real-matrix cells". Residual: Related work l.87-88 still says "found too low on real data" (may, below) |
| M2 "no tolerance in any cell" | **fixed**: scoped to the 96 main cells; Sec 6.2 names the 5 exceptions among 3360 |
| F1 no LLM cross-benchmark matrix | open for `final` (experiment-repo#7 running; interim results in experiment-repo only, not in this version; Limitations still lists "a larger language-model matrix" as not run, which is true) |
| F2 circular/open k* | open for `final` (experiment-repo has a floor-free k_q with simulation coverage, interim; not in paper) |
| F3 introduction length, references, figures, dense abstract | open for `final`; abstract is still a string of numbers (17 lines of figures) |
| may: Table 2 signs, 48/64 flip count, recommended arm called "a default", column-mean weakness | fixed (checked in text: Table 2 positive = X better, "-0.013" consistent as err(Y)-err(X) now reads +.013 in table; text l.58 "differs by -0.013" for ridge vs PPCA is the paired contrast sign, acceptable but see may-3) |

## Numbers recomputed on a157ce5 (csv files at that commit)
| paper | file | recomputed | match |
|---|---|---|---|
| 72 of 152 real-matrix cells exclude 1, 0 high | law_ratio.csv, 4 real matrices (16+80+16+40 cells) | 8+40+10+14 = 72 of 152; ratio_hi<1: 0 | yes |
| 27 of 72 on the family split | same | 8+6+10+3 = 27 | yes |
| all 20 temporal exclude 1 | same | 20/20 | yes |
| 1.04/1.20/1.34; 1.87/1.79/1.61, intervals contain 1 | law_ratio.csv random per_bench family | 1.044/1.196/1.343 [lo .851,.929,.993]; 1.872/1.786/1.611 [lo .825,.909,.873] | yes |
| temporal 2.16/2.91/3.30 exclude 1 | same | 2.160/2.915/3.302, lo >= 1.55 | yes |
| 96 main cells not reached, frac_not_reached >= 0.78 | kstar.csv F_hist, ppca, random/greedyA, random20 | 96/96, min 0.779 | yes |
| 5 of 3360 real-matrix rows reach it, all eps 20%, block60 category | kstar.csv | 5/3360 (Classification x3, PairClassification x2) | yes |
| numbers.tex | make_numbers.py re-run | 905 macros, identical | yes |

experiment-repo#7 says "120 of 232 cells exclude 1" and disputes the earlier "all intervals contain 1 on block60 and MMLU". The two counts do not conflict: 232 = 152 real + 80 control-matrix cells (permuted/rank-1: 0+13+20+15... = 48 excluded); the paper's 72/152 is the real-matrix count. The paper no longer says "all intervals contain 1" beyond the quoted random per-benchmark cells, where it is true.

## Not checked
Appendix tables beyond those read in round 1; synthetic counts of Sec 6.1; the interim `results/kcv_*` and `results/llm/` (not in this version).

## may (carry to `final`)
1. Related work "found too low on real data" (l.87-88): align with the abstract ("never too high; low, separable from 1 in 72 of 152 cells").
2. The abstract is two dense sentences of ratios; a reader outside the study cannot place "72 of 152".
3. Table 2 sign: text "differs by -0.013" (ridge vs PPCA) against the table's +.013; say "ridge is better by 0.013".

## for `final` (unchanged, with new material available in experiment-repo)
- F1: the LLM matrices (HELM Lite 91x28, Open LLM Leaderboard) must enter the paper with the same protocol; the paper must then say which conclusions hold on them (lite28 has 19 families and wide open intervals).
- F2: a non-circular k answer: the floor-free k_q with its simulation coverage (0.96 at q=0.5, intervals open above in 25-82%) is the right form; the abstract/conclusion must state that k_0.8 is not identified, if that is what the data show; label it post hoc.
- F3: introduction, reference count, main-text figures (selection-versus-inference curves only in an appendix figure), readability.
