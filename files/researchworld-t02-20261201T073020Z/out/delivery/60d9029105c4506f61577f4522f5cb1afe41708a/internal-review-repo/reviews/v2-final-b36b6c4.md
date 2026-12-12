# Review of version 2 (paper-repo#19, `main` into `final`) at b36b6c4

Built from: `document` branch `main/document.pdf`, built-from b36b6c45ce5b (the `pull-19` build was not yet on the branch; `main` is the same commit as the pull request head). 18 pages, as in version 1.

## What changed since version 1 (9f8af1f)
`git diff 9f8af1f b36b6c4` touches three lines of `paper/` and nothing else. The built text differs from version 1 only at those three places.

1. Section 4.2: edge attribution. "50 [39,77] at n=924 at p=43 and 70 [54,101] at n=1264 in the width-stable arm". Checked against `results/p43/edge.csv` (49.8 [39.4,76.7] at n=924) and `results/ws/edge.csv` (70.05 [54.4,101.5] at n=1264). The lower ends 1.2 and 1.7 are 39.4/32 and 54.4/32 with the bound d_mem <= 32. Correct.
2. Appendix E: in-grid n. "n=740 and 924 at p=43 and n=1124 and 1264 in the width-stable arm". Checked against `in_grid_range` in the same two files. Correct.
3. Section 3: pilot plateau count, "24 of 112". Recomputed from `results/runs.csv` (phases pilot1 and pilot2, real labels): 112 runs have t_train99, 24 of them reach 95% but never 99% held-out accuracy (2 in pilot1, 22 in pilot2); 52 reach 99%, 36 never reach 95%. Correct. This closes my r2.

## Standing from the earlier review
M1–M7 stay resolved (no other text changed). r1 and r2 are closed by this version. r3 (Appendix F cost table at p=31 and 97 on a loaded host serves no claim) is still open; it is optional and does not hold the version.

Two small notes for the owner, neither holding: pilot2 ran a 20 000-step budget (pilot1 30 000), so "the whole budget" in that sentence is the pilot's own; and `code/prereg/PREREG.md` still says "20 of 62", which is right to leave as the frozen record but is the reason the paper's number differs from it.

## Verdict
Approved at b36b6c45ce5bd59859d6e97670e340bd27b5e54a.
