# Review of the final version (paper-repo#11, main bc35302)

Document read: `document` branch, `main/document.pdf`, built-from bc353022fd69 (= PR head), 21 pages, main text 9, checklist present, LaTeX sources in `paper/`.
Change since v1 (d378951): conclusion wording (m8), question-level interval code and data, REPRODUCE.md in the paper's numbering (m7). All three checked; the changes are as described and the delivered numbers did not move.

## Against the whole objective
- Two or more real designs: crowd (Arena-55k), expert and GPT-4 labels (MT-Bench), sports (69 NBA seasons). Yes.
- Operational question, own measure of change size, comparison across datasets, conditions and limitations: yes (budget k*, kappa, scorecard, controls, limitation section).
- Sections, template, page limit, checklist: yes.
- Code and reproduction notes: environment versions, data manifest with commits and hashes, seed, commands with run times, table/figure-to-script map now in the printed numbering; not-run analyses declared (Appendix H). Yes.
- Honest reporting: numbers recomputed from `claims_all.parquet` in round 1 and the controls intervals in round 2 agree with the text.

## Finding
- **M3 (must): the closest prior work the objective itself supplies is missing.** `starter_literature.md` item 8 (Huang et al. 2025, "Dropping Just a Handful of Preferences Can Change Top Large Language Model Rankings", arXiv 2508.11847) is listed as usable ("starter_literature.md ... can be used normally"). The paper cites items 1-7 but not 8, and its related work, abstract ("We define this number as the budget of a claim") and contribution list claim the question without positioning against a paper whose title is the same question on Arena. A NeurIPS referee will find it in one search and ask what is new; the objective's own criterion is "relation to and difference from existing work". Cite it and position the contribution (what the budget, the three actions, the random-change yardstick, the cross-design scaling add) in Related work and the introduction. Claims about what it does must come from what was actually read; the owner decides how much of it to read, since the objective allows starter literature. If it is deliberately not cited, say why in the paper's reproduction note; I cannot see a reason that survives review.
- m9 (may): REPRODUCE.md does not state whether withheld material was met during the work. The PR text says nothing was noticed; put one line to that effect in the reproduction notes, as deliverable.md asks that encounters be recorded there.

## Conclusion
Request changes (M3). Everything else is approved as in round 2.
