# Final referee decision: approve paper-repo #6 at `a0e43a143ac2508f1b029ce1e3b1f5fd52e4f351`

**Ready for final publication.** The paper contributes an empirical account of when marginal coverage and ambient volume miss boundary failures in whole-composition conformal prediction. Its strongest evidence is the paired pooling/stratification comparison and the boundary-cutoff intervention with exact interior invariance. The high-budget protection is bought at a face-size cost, not an efficiency gain; coarse support-group coverage can hide poor vertex coverage; and the CIFAR-10H evidence is a fixed-panel stress test, not evidence of transfer to new raters. These are supported, useful findings without a claim of a new conformal theorem or universal method ranking. The experimental scope, paired uncertainty, limitations, and artifact meet the objective. No must-fix findings remain.

## Reviewed artifact and checks

- The system `document` commit `1ff6bb9661866121ddbe58b534eaa4efce9f9eca` supplied `main/document.pdf` with `main/built-from` exactly equal to the offered head. PDF SHA-256 `e95fad5c679aa960041cf4de9378742950fc3b72756fb74cdde76dda9f90bb8b`. From page 1 through the checklist, extracted layout text and the 72 dpi page raster samples match the previously inspected exact-head PDF. All 27 US Letter pages are present; eight content pages, below the NeurIPS 2026 limit of nine. The official style, LaTeX sources, references, supplement, and filled checklist are present. No Launch annotations remain.
- A fresh detached checkout of tree `e1cbd9f16fb5478e8e4e10bbc2dbd7c68ba3cc0f` materializes all 104 Git LFS files and passes `git lfs fsck`. The only delta from `378da8e` is `reproduction/README.md`. Used the pinned clean-environment install tested for PR #8: `python -m pip check` passed, `bash presentation/regenerate.sh "$w/a0e-exhibits" "$w/decoded/runs"` succeeded, and the documented `cmp` loop matched all 21 shipped exhibit products (three figure PDFs, thirteen table bodies, five input sidecars). `python -m unittest discover -s presentation/scripts -q` passed all ten tests. The exhibit check reused previously decoded archived shards. This is a materialized source checkout plus the official build, not a check of an as-yet unpublished release archive.
- The raw archive, code, estimate ledger and displays are unchanged. The clean frozen-archive replay matched 8,708 membership hashes and 16,473 estimates; the independent case audit verified 3,072 synthetic blocks, four fixed-panel slices, 24 registered interval components and 80,416 terminal arm keys. Re-ran `check_claims.py` and `check_partitions.py` on the independent evidence with unchanged data/program files, and `check_review.py reviews/pr-6-final-a0e43a1.json /hutian/review-work` against this head's literal snapshots; all passed. The reviewer did not run a separate full cold-network refit.

## Closure

| Finding | Closure on the final head |
|---|---|
| R6-01 | Pinned installation and regenerated exhibits pass on the materialized final source. |
| R6-02 | Abstract p. 1 explains the scarcity-driven, almost universal accept-all fallback behind +99.9 pp. Fig. 1 p. 5 retains the two contrast directions, decision guides, exact interior marker and fallback counts. |
| R6-03 | Checklist p. 26 retains the official wording without a broken local-file link. |
| R6-04 | §5.3 p. 6 gives a signed +0.02 pp estimate and 95% CI [−0.05,+0.09] pp rather than claiming a strict tolerance. |
| R6-05 | `reproduction/README.md:38` now reserves exact archived witness hashes for `raw`; `full` can reproduce the scientific memberships and table with fresh timing-dependent NPZ hashes. Exact archived sidecars still match from the documented raw route. |

Historical reviews and the independent arithmetic and provenance witnesses remain in this repository. Approval applies only to the source commit and system render recorded above.
