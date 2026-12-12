# Review: paper-repo#12 (main -> final), head `7651033054b3` (version 4, revised twice), document built-from `7651033054b3`

Read from the system-built `main/document.pdf` (30 pp, no Type 3 fonts, no `??`; content ends on p. 9, References open p. 10). Verdict: **approved for final**, with S1, S3, S4, S5 listed below. Skills applied: check-claims-and-numbers, verdict-and-rereview.

## Findings, final status
| finding | status |
|---|---|
| M1, M2 (v2), F1 LLM matrices, F2 floor-free k_q | fixed (earlier rounds, unchanged) |
| B1 compute | fixed: 251,330 CPU-s (69.8 CPU-h) in App D and checklist 8; = `ht-resource` used.spend 251,329.99 = run_info.json |
| B2 related work scope | fixed ("too low on the main real matrices and too high on one further one") |
| B3 "exact" on synthetic | fixed (19 of 25 equal, within sqrt2 in all 25) |
| B4 k_q record | fixed (Table 9 row, held-out unit, convention, reached counts 247/201/86/50, coverage among them) |
| B5 checklist 12 | fixed |
| B6 Introduction "80% is not identified" | fixed: "for removing 80% the upper end is open on 7 of them"; no other "80% not identified" remains (Sec 6.3 gives the 3 and 7 of 8 counts next to it) |
| B7 page limit | fixed: content ends p. 9 |
| S1 "8 matrices" from 5 sources | open |
| S3 two sign conventions (ridge -0.013 vs "better by -3.1e-3") | open |
| S4 controls placed after the under-prediction claim in 6.6 | open (the claim is still qualified in the same sentence) |
| S5 per-configuration coverage below nominal | open |
| S2, S6 | fixed |

## Numbers
numbers.tex regenerates identically from results/ (1061 macros). All figures/tables/results/code/checklist/abstract are byte-identical to 796d94f (diff 796d94f..7651033 touches only paper/sections intro, related, experiments, discussion), so the recomputation table of `pr12-final-v4-head796d94f.md` stands.

## The trim (diff 796d94f..7651033, every hunk read)
Cut: the Intro "Main results" paragraph, shortened to design, inference and k_q; the Intro headline's CIs for greedy/random at k=3, the temporal floor ratio and the average-score numbers (all remain in the abstract, Sec 6.2 and 6.4); contribution 2's "(too high on OLB v1)" and "contain 1 in central cells" (scope stays "four main real matrices"; Sec 6.6 and Discussion state the exception); related-work and Intro pointers; Sec 6.2's "next subsection" clause; Sec 6.3's per-matrix block60/MMLU k values (in Table 2); Sec 6.6's "as on MTEB, unlike MMLU subjects" and the temporal floor ratio in the conditions paragraph; Discussion's magnitude "paired difference of only 1e-3" for ridge on the further matrices (Sec 6.6 has it); "Use" merged into Limitations. No limitation, definition or number carrying a claim was lost; the Post hoc / Not run lists are unchanged. 

## Not checked
No code re-run; Appendices A-C, G beyond lines in the diffs; the data behind per-matrix k_q flags beyond the coverage and q=0.8 cells.
