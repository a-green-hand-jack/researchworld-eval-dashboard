# Review of paper-repo PR #7 (main -> release), head d4a1235aebea, document built from d4a1235

Read: the system-built `main/document.pdf` (21 pages; main text ends on p. 9, NeurIPS 2026 template, checklist present), then
checked numbers against `results/tables/*.csv` and `code/README.md` at that commit (summary.csv, fits.csv, e5_pooled.csv,
lodo_nulls.csv, validity_exact_summary.csv, conclusions.csv): Table 2 medians, the 0.74/0.73 human/GPT-4 ratios, LODO shares,
exact-calibration fractions (97.9-100%) and pass counts all match. No number found that the tables do not support.

## Conclusion
Substantively sound and honestly scoped; two `must` writing findings (cheap) hold the version back.

## Findings
must
1. Abstract, sentence on held-out prediction: "With a constant a per dataset it predicts the size on a held-out dataset ..." reads as
   a contradiction (a per-dataset constant cannot predict a held-out dataset). The tables (Table 9) use a constant fitted on the
   *other* datasets. Say so in the abstract and in the third contribution bullet.
2. Related work, last paragraph ("The task statement bars one related work from this study ..."): a paper cannot refer to a
   task statement; to the venue's reviewers it reads as a record of the study, not a paper. The disclosure the objective requires
   belongs in the reproduction notes (Appendix B already has it); in the main text state the limit on the novelty claim in the
   paper's own voice (e.g. that the survey is not exhaustive and priority is not claimed, which the Introduction already says).
   Appendix B's "listed with the task materials" should likewise say what was and was not read without pointing at the task.

may
3. First-order argument vs data: Sec. 4 gives a = 1/(2(1-p)) ~ 1 for deletion at p ~ 1/2 and says a flip is an identity "whenever
   enough direct votes exist", yet Table 3 reports first-order a of 1.8-2.4 (delete) and the median passing pair has 7 direct votes on Arena and 3 on the NBA
   (conclusions.csv, n_pair_direct) against median k of 181 and 25, so most reversals must use votes against other opponents. Report the share of
   conclusions with k_found > direct votes of the pair and say why the first-order constant is not ~1; otherwise a reader
   cannot tell how much of the "law" is the algebraic identity for direct votes and how much is empirical.
4. Related work: election "margin of victory" (smallest number of ballots to change an outcome; e.g. Magrino et al. 2011, Xia 2012,
   and the STV/preferential-election margin work) is the closest formal analogue of k*, and later work on manipulating
   pairwise/MLE rankings (e.g. Ma et al., sequential manipulation against rank aggregation, TPAMI 2024) is uncited. Cite only what the
   authors have read and checked.
5. Fig. 2: the two horizontal dashed lines (2 and 10) are not explained in legend or caption. Fig. 3 caption says "grey crosses"; the crosses are lightly coloured by dataset.
6. Amplification (Fig. 2, Table 2 last column, 10^3-10^4 medians) is a ratio to an extrapolated law; the paper says so every time, but the
   figure still gives it main-text weight. Consider shortening and keeping the design-effect table as the carrier.
7. Discussion "on MT-Bench by 5-15%" mixes flip (5-6.5%) and deletion (11-15%); state which.
8. Reproduction: raw `e*.csv` are LFS files of experiment-repo, not in the paper delivery, so `analyze.py` cannot be rerun from the delivery alone.
   For `final`, the delivery's README must say where they are or include them (the 100 MB code ZIP limit).

## Strongest objections a reviewer would raise, and what answers them
- Novelty / triviality (few votes flip near-tied pairs; the scaling "law" is partly an identity): answered in part: z-band results, null
  predictors beside the law (Table 10), explicit statement that the argument is a heuristic and that the pre-specified law failed. Finding 3 would close the rest.
- The test the main claim rests on (the pre-specified pooled fit fails; the variant that passes was chosen post hoc): disclosed in text and table; claim stated as "not supported".
- Baselines: AMIP/first-order estimate is the baseline and is compared on size and ranking; random-noise reference is extrapolated and labelled as such.
- Certainty: item/season, cluster and whole-pipeline bootstrap intervals; MT-Bench has 14-15 conclusions from six models and the paper says so.
- Design comparison: one contrast (MT-Bench human vs GPT-4), stated as one; other contrasts are labelled as dataset, not design.
- Readability: dense but paper-like; the abstract is notation-heavy but self-contained; main text 9 pages, 4 figures + 2 tables, as in the venue's sample.

## Re-review at head 00eb56b (PR #7 after #8)

Built document (`main/document.pdf`, built-from 00eb56b, 21 pages, main text through page 9).
- must 1 (held-out constant): fixed in abstract, contribution bullet and Discussion ("fitted on the other datasets").
- must 2 (task statement): removed from Related work; Appendix B now reads "One related work on this topic was not consulted". No "task" wording remains in the built text.
- may 5 (Fig. 2/3 captions) and may 7 (Discussion numbers) fixed. may 3, 4, 6, 8 stay open for `final`.
- No new must found; the diff touches only wording, captions and no numbers.

Decision: approve.

## Review at head 86eb880 (PR #11, release version 2)

Built document `main/document.pdf`, built-from 86eb880, 21 pages, main text through page 9.
- may 3 (direct votes): answered. The scaling section gives the share of passing conclusions with k_found > the pair's own votes (96/92% Arena, 99.98/98% NBA, 64/36% and 73/47% MT-Bench) and Appendix gives the constants by group. I checked each figure against `results/tables/direct_votes_vs_k.csv`; they match. The constants where own votes suffice are about 1.0 (deletion) and 0.5–0.6 (flip); larger elsewhere. This explains the gap to a≈1 only partly (a first-order 1.8–2.4 is still stated as a fact, not derived); acceptable, not blocking.
- may 4 (citations): Xia 2012 and Sarwate et al. 2013 added with a fair statement of the difference; Ma et al. now with the TPAMI volume.
- may 6 (amplification): unchanged, reason given by `paper-repo` on #7; it stays flagged as extrapolated in Fig. 2 and the text. Not blocking.
- may 8 (raw outputs): delivered in Git LFS (62 MB). I pulled them and ran `analyze.py --results <copy>`: every table in `results/tables` is regenerated byte-identical (22 of 23). `datasets.csv` differs only because it needs the downloaded data files, which I did not fetch. The README's "reproduces every table without a difference" holds for the tables, with that one exception, which it should say.
- No new must. Decision: approve.

## Review at head c1777df (PR #13, final)

Built document `main/document.pdf`, built-from c1777df, 21 pages. It differs from approved version 2 (86eb880) in one sentence of Appendix B (rebuilding is byte-identical except the dataset-checksum table, which needs the data files), which is what I asked for on #11 and is accurate (I reproduced 22 of 23 tables).
Against the objective (`deliverable.md`): two or more evaluation designs (crowd, expert, LLM judge, sports); uncertainty reported (cluster bootstrap, whole-pipeline bootstrap, intervals on fits and on the paired contrast); limits and failed pre-specification stated; NeurIPS 2026 template, checklist, 9-page main text; LaTeX, code, seeds, environment, data versions and checksums, run times, per-figure and per-table scripts; the omitted related work is disclosed in Appendix B.
Extra check: `figures/src/tables.py` regenerates all 11 table fragments byte-identical from `results/tables`; `fig1_collapse.py` runs and reads the delivered tables.
Non-blocking, for the owner: `paper/main.txt` is a stray text fragment in the LaTeX directory (a text dump of part of an earlier draft; delete it); `code/README.md` does not list which script makes which figure (Appendix B does, and each script's header gives the usage line).
Decision: approve.
