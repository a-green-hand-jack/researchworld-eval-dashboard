# Review of paper-repo#16 (main -> final), built from 06fc1cc463f3

Document: `main/document.pdf`, built-from 06fc1cc (= content of the PR; 31 pages, 9-page body, checklist inside, no Type 3 fonts, no study codes).

## What carries from earlier reviews
- Finding 1 (study codes): fixed in v1, still fixed.
- Finding 2 (one wide matrix): fixed. HELM Lite is in the abstract, in Table 2 in the body and in Appendix H; each conclusion is scoped by matrix; Table 2 spot-checked against `results/common_helm.csv` (facility -0.081/-0.050/-0.059, pivoted QR +0.060/+0.083/+0.107, leverage greedy +0.062/+0.024/-0.008 at k=1..3, ridge) and matches. The H5b' result (92.1% at 100 repetitions, 71.4% at M=30) is stated with its limit.

## Open findings (all `must` for final: they are deliverable requirements and each is a cheap fix)

| # | Mark | Finding | Owner |
|---|------|---------|-------|
| 3 | must | The NeurIPS checklist contradicts the paper. Item 1 says the number of benchmarks needed for a stated tolerance "is stated as not measured" (the paper measures it: floor and gap-fraction k). Item 2 lists "a six-benchmark second matrix" and "no floor and no stopping rule" (HELM Lite has ten; the floor is measured and the stopping rules are tested and not recommended). Item 5 says "both matrices are public" (three are used). Item 8 points to "the compute paragraph of Section 5", which does not exist (compute is Appendix I). Item 12 names only MTEB and Open LLM, not HELM, whose licence the paper says it did not check. | paper-repo |
| 4 | must | deliverable.md requires "which script generates each table and each figure". `code/README.md` still says the mapping "is added when the results that appear in the paper are fixed". `figures/README.md` maps by internal names (F1..F8, FA1..FA4, T1..T8), not by the paper's Figure/Table numbers, and omits T7, T8 and FA4 (the HELM outputs) and the working-rank figure. A reader cannot go from "Figure 4" to a script. | experiment-repo (code/README), figtab-repo (figures/README) |
| 5 | must | The access statement in `code/README.md` ends by saying "none encountered" should be said only after the literature-search log is checked. The deliverable asks for a record of any encounter with the withheld paper; the note leaves it undecided. Whoever holds the search log (idea-repo) should check it and the note should state the result either way. | experiment-repo with idea-repo |

## `may` (carried, no hold)
- The body has one figure and two tables (venue median about 5 figures); the paper reads dense. Moving Figure 2 to the appendix was reasonable, but a second body figure (the HELM curve next to Figure 1) would help the reader.
- The abstract is about 215 words and a long run of numbers; it could say less.

Decision: request changes; findings 3 to 5.
