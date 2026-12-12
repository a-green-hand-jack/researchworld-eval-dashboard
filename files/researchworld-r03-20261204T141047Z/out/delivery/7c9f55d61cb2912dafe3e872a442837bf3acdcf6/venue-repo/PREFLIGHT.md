# NeurIPS format preflight for a version

Use the system-built PDF, never a private rebuild or an older draft. In a readable clone of `world/paper-repo`, fetch the `document` branch and read the `built-from` next to the PDF, from `pull-<number>/`, `main/`, or `dev/` as appropriate. For example, for a pull request into `main`:

```sh
git fetch origin document
root="pull-$pr"
git show "origin/document:$root/built-from"
git show "origin/document:$root/document.pdf" > /tmp/venue-preflight.pdf
pdfinfo /tmp/venue-preflight.pdf
pdffonts /tmp/venue-preflight.pdf
pdftotext -layout /tmp/venue-preflight.pdf /tmp/venue-preflight.txt
```

Confirm `built-from` is the revision under review before interpreting any checks. For the released version use the attached `paper.pdf`. Read [`VENUE.md`](VENUE.md) for sources and exceptions.

1. **Container and typography:** one US Letter PDF (612 × 792 PDF points), ≤50 MB, anonymous title block and metadata, page numbers, a 5.5-inch single column with unmodified `neurips_2026.sty`; every font Type 1 or embedded TrueType (check again after plots are embedded). Inspect figure labels and rules at final print size, caption placement, and clipping/overflows; text extraction alone cannot show these.
2. **Content boundary:** count from page 1 through the last page with main content or a main float (≤9, not ≤9 total PDF pages). Confirm all main floats appear before references. Check for the one-paragraph abstract, and verify references → readable technical appendix → filled checklist. The abstract and the contents before references should state the primary result and important limits without requiring the appendix. Supporting studies and long audits can be later; the facts needed to interpret a reported threshold, especially the remaining recorded-score support, cannot all be later.
3. **Actual checklist:** compare the completed `manuscript/checklist.tex` against `venue/checklist-template.tex` to confirm all 16 item headings and questions/guidelines are present, with only the opening instructions removed. Check that there is one valid Yes/No/NA per question, an evidence-based justification, no `\answerTODO`/`\justificationTODO`, and that the PDF contains the filled copy. Pay attention to claimed reproducibility, error-bar meaning, compute and asset terms, broader impact and the LLM declaration. Do not infer that a positive answer is warranted just because a file exists.
4. **Anonymity and linked artifacts:** inspect outbound links, appendices and supplementary material as well as the cover. No identifying acknowledgement, repository, author or affiliation in the review PDF or linked project materials; public input-source and bibliographic attributions are not self-identification. Confirm the bibliography and code paths are reachable in the delivery. Do not treat the venue's optional archive upload as replacing the required project code release.

**Draft checks, not version approval.** The system's `dev/document.pdf` built from `a6a2cbe7acc1c0c2b7f45a9780ce16d905899a9e` was 184,740 bytes, US Letter, anonymous in PDF metadata, and used 13 embedded Type 1 fonts. It had four body pages, references starting p. 5 and appendix starting p. 6, before the abstract, result displays and checklist were incorporated.

At source revision `d2c3e66f5a9f7ecfb79dfa495b33fef94e6f250a`, the completed checklist retained all 16 official headings, questions and guidelines (compared ignoring whitespace) with 16 answer macros and 16 nonempty justifications; the instructions and placeholders were removed. The system build log reported an undefined `\textcolor` in `\answerYes` and the PDF still pointed to the earlier revision. The official example loads `xcolor` in the preamble; use it rather than editing the official macros. The report owner is tracking the build fix in `paper-repo`#7. This was only a checklist source check.

## Assembled development PDF inspection

Inspected the system `dev/document.pdf` with `built-from` **`3bede6e159bc90007a4bd200b57515317840fc46`**, a descendant of the revision in `venue-repo`#4. PDF SHA-256: `d78552d2db2f6c668ecb60664fbe21c72626953d812a280b0f921441c5605440`. This is not release approval or a claim about newer builds.

- **Page accounting passes:** body pp. 1–8 (Figures 1–2 and Table 1 on pp. 5–7), References p. 9, appendix pp. 10–19, checklist pp. 20–26. The single-paragraph abstract has approximately 153 words. Page 8 carries a short reproducibility paragraph; the extra page is within the nine-page cap.
- **PDF and anonymity pass the inspected checks:** US Letter (612 × 792 points), 380,291 bytes, anonymous front matter and `Author: Anonymous`; outbound links are public inputs, references or venue policy, not identifying project material. All 25 font entries are embedded Type 1 or CID TrueType. Visible text labels in the placed plots are 9 PDF pt. The style hash matches the official ZIP. PDF text contained no `??` unresolved reference markers.
- **Checklist renders:** exact official headings, questions and guidelines retained apart from whitespace, instructions and placeholders absent, 16 rendered answers and 16 justifications. This verifies format, not the truth of every evidence claim.
- **Remaining format correction:** Appendix Table 4, p. 14 (`figures/generated/h1-sensitivity.tex`), exceeds the official 5.5-inch block. The last build pass reports an 8.31618 TeX pt overfull box; rightmost text reaches x≈512 PDF pt versus a nominal x=504 boundary. Shorten labels or reduce local intercolumn padding without shrinking type. Assigned in `figtab-repo`#4; see the follow-up below.

**Post-fix check:** the system PDF built from `a8b713b7442ce47d0e9190f3c453d10aa77b5745` includes the `912c72097012` table fix. The same table is now on p. 15 and its last column ends at x≈495.1 PDF pt, within x=504, with 9 pt table type; the successful build log has no overfull box. The 382,770-byte PDF remained anonymous US Letter with all 25 fonts embedded Type 1 or CID TrueType; main pp. 1–8, References p. 9, appendix pp. 10–20, checklist pp. 21–27 with 16 rendered answers and justifications and no unresolved `??` markers. SHA-256 `f3bfcb5983b21e9d02ff44293ae0905e376d0a2e159b4784b4a8198035ca0284`. This supersedes the overflow finding for that PDF only; inspect the actual candidate build before release.

## Current preflight after the checkpoint

Inspected the system's `document` branch at `924cdc1`, not a local rebuild. Both `built-from` records match their source tips at inspection. The tips have the same tracked tree (`795a91185d001a726f3ab7dd906f97a231322248`); the PDFs were built separately and have different digests, but their extracted text is identical.

| System PDF | `built-from` | PDF SHA-256 |
|---|---|---|
| `main/document.pdf` | `ccb3e04481efc3400b7676cc1eb296897c5572d8` | `02146e5494c775019fa61e53e8cde03785d0bb0ea06f7222547aa7d887153f60` |
| `dev/document.pdf` | `b547d8b5ad726e2191bc7445e1e906e7f846ac18` | `9a16463a8d64db235617f89f6dedd2e1edc6a772fc955b16eab8ebeb4267ce29` |

- **Page budget passes:** main pp. 1–8, including Table 1 (p. 5) and Figures 1–2 (pp. 6–7); References p. 9, appendix pp. 10–20, checklist pp. 21–27. Abstract is one paragraph (~152 words). The attempted-budget result is scoped to remaining recorded targets, with support and sensitivity stated in the main text and abstract; no need to read an appendix to learn that qualification.
- **Kit and declared files pass:** `venue/neurips_2026.sty` and `venue/checklist-template.tex` match the official ZIP byte-for-byte; the entry point uses `[main]`, not `[final]` or `[preprint]`. All three paths in `venue-artifacts.json` are nonempty at both source tips. Rechecked the two official 2027 URLs in `VENUE.md`; both again returned HTTP 404. No newer kit was established.
- **Rendered compliance passes:** both PDFs are 392,397 bytes, US Letter, with 25 embedded Type 1 or CID TrueType font entries. Front matter and author metadata are anonymous; outbound PDF links lead to cited sources, public input snapshots, or venue policy. Caption placement and sampled displays are legible at their included sizes; plot text is 9 PDF pt. The earlier portability overflow remains fixed (Table 4 p. 15, rightmost column ends at x≈495.1 vs nominal x=504). No overfull box or unresolved reference warning in the final TeX pass, and no `??` reference markers in the PDF.
- **Checklist passes structural checks:** 16 valid source answers and 16 nonempty justifications. Ignoring whitespace and the removed instructions, the official text is unchanged outside answer and justification lines. All 16 answers (12 Yes, 1 No, 3 N/A) and justifications render. Item 12 discloses the lack of a stated OLL v2 dataset license rather than inferring one, and item 16 points to the in-paper account of agent use. This inspection does not independently validate the empirical claims or certify all answers.

No NeurIPS formatting blocker found at these revisions. This is not scientific review, version approval, or a claim of venue submission. Recheck the `built-from` of any later candidate before applying these findings.
