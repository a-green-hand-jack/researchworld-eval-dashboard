# ICML format checks on system-built proofs

## Integration PR #6 (`554c28aaccf6`)

At review, `paper-repo/document` contained a `dev/document.pdf` built from the exact PR head `554c28aaccf6e3f6b3fb82d5c30ab686c2a1ba2f`; no separate `pull-6/` was yet available. Document branch revision `d14fda016030abb7b5c2fb9a0e99b864426ca641`, PDF SHA-256 `cf00cf4d33264abb858a3441629ee3577d91ec6682cd24b1cbbf6b6476c6dcc7`.

- Official `.sty` and `.bst` (and shipped `fancyhdr.sty`) match the recorded kit checksums in `venue/BUILD.md`. The build declaration uses the tested pdfLaTeX/BibTeX invocation with the local kit; no research PDF was built locally for this review.
- The 277,104-byte PDF has 13 US Letter pages and anonymous author metadata. Counted body is pp. 1–6; one five-sentence abstract on p. 1; Table 1 p. 3; Figures 1–2 p. 4; Table 2 p. 5; limitations p. 6. Visual review of pp. 4–5 confirms captions on the correct sides, content within margins and both figures placed at readable full width. All 22 font rows reported by `pdffonts` are embedded Type 1.
- Unnumbered AI Disclosure and Impact statements precede the reference list on p. 7. The disclosure now names substantive uses and describes the checks carried out, separately from use of archived model judgments. Appendix follows references in the same PDF. No paper checklist is required by the published ICML requirements. This resolves the earlier disclosure finding (`paper-repo` #5).

These are venue-format checks for the integration review, not a decision on the study's scientific merits or an approval of any subsequent release revision.

## Earlier development proof (`8198a91ee376`)

Checked the system-built `paper-repo/document:dev/document.pdf` on 2026-12-07. This check is specific to `built-from` **`8198a91ee3765f7805c9fa2fb01e3913c98eac12`**, document branch `5d4537ea4ee49d707de69c8c50666fc16972a243`, PDF SHA-256 `3a919e569bd2966fef4474fc61339987f7b2be200d4185e69100cb3a24a962db`. It is not approval of a candidate or validation of research results.

| Check | Observation |
|---|---|
| `pdfinfo -f 1 -l 13` | Anonymous Authors; all pages unrotated US Letter. Single 276,428-byte PDF, below the conservative 10 MB target. |
| `pdftotext -layout` and page breaks | Counted body pp. 1–6, with a single five-sentence abstract on p. 1. Table 1 p. 3; Figures 1–2 p. 4; Table 2 p. 6. AI Disclosure, then Impact Statement, then References begin on p. 7. Appendix is in the same PDF after the bibliography. |
| `pdffonts` on each delivered `figtab/figures/*.pdf` | `radius-noise.pdf`: 2 font rows, both embedded Type 1; `matched-mt.pdf`: 3, all embedded Type 1. `pdfinfo` reports 486 PDF pt (6.75 in) native width for each. This resolves the artifact font finding in `figtab-repo` #4. |
| `pdffonts` on the complete system-built PDF | All 22 font rows embedded Type 1, including the plots. |
| Assistance disclosure | Statement appears correctly placed and distinguishes research assistance from archived GPT-4 judgments. This proof does not yet say how AI-assisted outputs were verified; the venue's published AI policy requires that information where applicable. |

Recheck the exact reviewed candidate: verify `built-from`, count actual occupied body pages including all deferred main floats, inspect caption order/readability and margins, run `pdfinfo` and `pdffonts`, and read the end statements and appendices. Do not infer a final format pass from this development proof.
