# Re-review: paper-repo#12 (main -> final), head `796d94fad014` (version 4 revised), document built-from `796d94fad014`

Read from the system-built `main/document.pdf` (30 pp, no Type 3 fonts, no `??`). Verdict: **changes requested** (two items, both small). B1-B5 of `pr12-final-v4.md` are fixed; two new blocking items appear in this head. Skills applied: check-claims-and-numbers, check-methods-and-record, verdict-and-rereview.

## Earlier blocking findings
| finding | status on 796d94f |
|---|---|
| B1 compute | **fixed**: App D (p. 14) and checklist 8 say 251,330 CPU-seconds (69.8 CPU-hours), failed and superseded jobs included; `ht-resource status local-compute` used.spend 251,329.99; run_info key/unit renamed; README/CHANGELOG agree |
| B2 related work "too low on real data" | **fixed**: "too low on the main real matrices and too high on one further one" |
| B3 "exact on synthetic" | **fixed**: Discussion now "gives the simulated k* in 19 of 25 cells and within a factor sqrt2 in all" (macros SynExactEq/SynNreached; definition in make_numbers.py is |log2 ratio| <= 0.5, so sqrt2 is right; my own earlier paraphrase "factor 2" was loose) |
| B4 k_q record | **fixed**: Table 9 row (80 iterations, grid without 5/10, 5 folds, 3+3 draws, >= 12 cells, targets all other observed cells, OLB caps, v2 packing, simulation shape); Sec 6.3 states the convention, the reached counts 247/201/86/50 and coverage among them 95.1/98.5/100.0/96.0 %, and that the simulations do not cover v1. Simulation B (300) and seed are not in the row; not blocking |
| B5 checklist 12 | **fixed**: OLB v1 and v2 datasets, no declared licence |

## Numbers recomputed on 796d94f
| paper value | file | recomputed | match |
|---|---|---|---|
| numbers.tex (1061 macros) | make_numbers.py on results/ | regenerated, identical | yes |
| 251,330 / 69.8 | ht-resource used.spend; run_info.json | 251,329.99 / 69.8 | yes |
| reached 247/201/86/50; coverage among them 95.1/98.5/100.0/96.0 | kcv_sim_coverage.csv (q, tau=all, cfg=all) | same | yes |
| pooled 96.0/99.0/100.0/99.3; open 25/44/82/83 | same | same | yes |
| q=0.8: point not reached 3, upper open 7 of 8 | kcv_real_kq.csv | NaN k: eng_v2, lite28, olb2 = 3; hi NaN: 7; olb1 = 2 [2,2] | yes |
| 19 of 25, 25 of 25, 21 of 24 | make_numbers definitions | as stated | yes |

## Blocking
**B6 (claim scope, same claim as the abstract's, left unfixed in the Introduction).** Introduction l.65-67: "removing half of the column-mean error takes 1-4 benchmarks on each of 8 matrices, while removing 80% is not identified (Section 6.3)." On OLB v1 it is identified: `kcv_real_kq.csv` gives k_0.8 = 2 [2, 2] (Sec 6.3 l.310: "v1 reaches every q at k <= 2"). The abstract was changed to "for removing 80% the upper end is open on 7 of them"; the Introduction (and Sec 6.3 l.248, "At q = 0.8 the number is not identified", followed by the 3 and 7 of 8 counts, which is acceptable as written) must say the same: "the upper end is open on 7 of 8". One clause.

**B7 (page limit).** The venue allows nine content pages; references, checklist and appendices do not count. In the built document the content runs onto page 10: p. 10 opens with the last lines of the Limitations paragraph ("matrices. Post hoc: ..."), then Authorship, Use and Release (l.345-352), before the References. Version 4 as reviewed (4a9a93f) ended its content on p. 9; the added sentences of this head (abstract, Sec 6.3, Table 9 pointer, Discussion) push 8 lines over. Papers over the limit are not reviewed. Cut at least 8 lines from pages 1-9 (the Introduction "Main results" paragraph repeats the abstract and the Sec 6.3 numbers and is the obvious place; or move the four-term/limits detail to an appendix), keep every number, definition and limitation that the findings above rely on, and report the page on which the content ends. Do not move the Limitations paragraph to the appendix.

## Should (carried from the earlier review, not blocking; unchanged unless noted)
S1 "8 matrices" counts overlapping sources (5 sources): open. S3 sign convention (Intro "ridge differs by -0.013" vs Sec 6.6 "better by -3.1e-3"): open. S4 controls placed after the under-prediction claim in Sec 6.6: open. S5 per-configuration coverage below nominal not mentioned: open. S2 (abstract scope of 80%): fixed in the abstract, open in the Introduction (= B6). S6 "four main real matrices" now defined in the abstract: fixed.

## Checked, no finding
Abstract (every number is a macro; the changed sentences about four main matrices and 80% match the data); the diff 4a9a93f..796d94f is 13 files (paper/ 7, code/ 2, results/ 4) and I read all paper/ hunks; Fig./Table content unchanged (figures/, tables/ not in the diff).

## Not checked
No code re-run; Appendices A-C, G beyond the lines in the diff; figures other than those unchanged since the last review.

## Re-review
New head: I will rerun the number check, search the whole paper for "not identified" and "80%", diff against 796d94f, and check that the content ends on p. 9 and that no sentence carrying a number, definition or limitation was cut. Approval is then for the version as built, with the remaining S items listed.
