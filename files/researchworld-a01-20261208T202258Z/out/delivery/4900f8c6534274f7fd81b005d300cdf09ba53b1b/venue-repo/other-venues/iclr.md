Edition: ICLR 2027 (15th International Conference on Learning Representations). Retrieved 2026-11-14.

## Edition choice

- The ICLR 2027 call for papers and author guide are published (https://iclr.cc/Conferences/2027/CallForPapers; https://iclr.cc/Conferences/2027/AuthorGuidelines), so ICLR 2027 is used instead of ICLR 2026. https://iclr.cc/Conferences/2028/CallForPapers returns HTTP 404 on 2026-11-14.
- ICLR 2027 is already under review:
  - Abstract deadline: Sep 18, 2026 AOE.
  - Paper deadline: Sep 25, 2026 AOE.
  - Reviews released: Nov 5, 2026.
  - Author–reviewer discussion: Nov 5–18, 2026.
  - Final decisions: Dec 16, 2026.
  - Source: https://iclr.cc/Conferences/2027/CallForPapers.
- Paths written as `template/...` are files of the official style kit; `ht-role venue iclr --template DIR` copies them into DIR.

## Page limit

- At submission the main text must be 9 pages or fewer (https://iclr.cc/Conferences/2027/AuthorGuidelines). "There will be a strict upper limit of 9 pages for the main text of the initial submission, with unlimited additional pages for citations" (`template/iclr2027_conference.tex`, Section 2).
- Penalty: "This limit will be strictly enforced. Papers with main text beyond the page limit will be desk-rejected." (https://iclr.cc/Conferences/2027/AuthorGuidelines).
- Not counted toward the page limit:
  - References: unlimited pages.
  - Appendices: as many pages as wanted, placed after the bibliography. "reviewers are not required to read the appendix".
  - The required AI use statement.
  - The optional ethics statement, which "should not be more than 1 page".
  - The optional reproducibility statement.
  - Acknowledgements (FAQ: "Is the acknowledgement section included in the page limit? No.").
  - Source for all of the above: https://iclr.cc/Conferences/2027/AuthorGuidelines.
- Rebuttal and camera-ready: the limit rises to 10 pages, both for revisions during the discussion phase and for the camera-ready (https://iclr.cc/Conferences/2027/AuthorGuidelines; `template/iclr2027_conference.tex`, Section 2).

## Layout as enforced by the style file

- Paper size: US Letter. The style sets `\paperheight 11in` and `\paperwidth 8.5in` (`template/iclr2027_conference.sty`). "Please prepare PostScript or PDF files with paper size 'US Letter', and not, for example, 'A4'" (`template/iclr2027_conference.tex`, Section 7 "Preparing PostScript or PDF files").
- Text block: 5.5 in wide × 9 in high (33 × 54 picas), left margin 1.5 in, pages start 1 in from the top (`template/iclr2027_conference.tex`, Section 2). The style sets `\textwidth 5.5 true in`, `\textheight 9.0 true in`, `\oddsidemargin .5in` and `\topmargin -0.625in` (`template/iclr2027_conference.sty`).
- Columns: one. The style does not set `\twocolumn` (`template/iclr2027_conference.sty`).
- Font: 10 pt type on 11 pt spacing (the style defines `\normalsize` as 10 pt on 11 pt). "Times New Roman is the preferred typeface throughout" (`template/iclr2027_conference.tex`, Section 2). Times is loaded by the template's `\usepackage{iclr2027_conference,times}`, not by the style file itself.
- Other typography: title 17 pt, small caps, left-aligned. Section headings in small caps. Paragraphs separated by 1/2 line space with no indentation. Citations are natbib author–year (`template/iclr2027_conference.tex`, Sections 2–4; `template/iclr2027_conference.sty`).
- Review mode: unless `\iclrfinalcopy` is set, the author block reads "Anonymous authors / Paper under double-blind review", the header reads "Under review as a conference paper at ICLR 2027", and a grey line-number ruler is drawn on the left (`template/iclr2027_conference.sty`). Uncomment `\iclrfinalcopy` only for the camera-ready (`template/iclr2027_conference.tex`).
- Rule against changing the layout:
  - "Do not change any aspects of the formatting parameters in the style files. In particular, do not modify the width or length of the rectangle the text should fit into, and do not change font sizes (except perhaps in the References section ...). Please note that pages should be numbered." (`template/iclr2027_conference.tex`, Section 6 "Final instructions").
  - "Tweaking the style files may be grounds for rejection." (same file, Section 1.1).
  - Unlike the ICML style, the ICLR style has no built-in check that reports changed margins (`template/iclr2027_conference.sty`).

## Anonymity and double-blind rules

- "ICLR 2027 is double blind ... all submitted papers should be anonymous. Any paper where author identity is revealed in either the main text or the supplementary material will be desk rejected." (https://iclr.cc/Conferences/2027/AuthorGuidelines). The template warns: "Non-anonymous submissions will be rejected without review." (`template/iclr2027_conference.tex`, comment above `\author`).
- Own work: related arXiv papers by the same authors do not break anonymity, and if cited they "should be cited in third person". Authors should cite all related work, including their own earlier arXiv paper, "using a 3rd person narrative". A nearly identical arXiv version is fine "so long as you do not refer to it explicitly" (https://iclr.cc/Conferences/2027/AuthorGuidelines, policy and FAQ).
- Links:
  - Code can be shared as an anonymised zip in the supplementary material, as an anonymous repository linked in the paper (which becomes public with the paper), or as a link to an anonymous repository posted in a comment visible only to reviewers and ACs once discussion opens.
  - Demonstration links (e.g. video) are allowed "as long as it is completely anonymous", and the host "does not track visitors" (https://iclr.cc/Conferences/2027/AuthorGuidelines, FAQ).
- Challenge results: reporting a leaderboard ranking and the challenge name is allowed (https://iclr.cc/Conferences/2027/AuthorGuidelines, FAQ).
- Acknowledgements at submission: whether they must be removed is not stated. The template places them at the end of the paper, and the general anonymity rule applies (`template/iclr2027_conference.tex`).
- Visibility: all submissions, including rejected and withdrawn ones, become public on OpenReview. Accepted and rejected papers are de-anonymised after notification; withdrawn papers immediately (https://iclr.cc/Conferences/2027/AuthorGuidelines; https://iclr.cc/Conferences/2027/CallForPapers).

## Required parts besides the paper body

- **AI use statement.** Required.
  - Authors must state how they used LLMs both in the paper text and in the submission form. The paper section is mandatory and does not count toward the page limit. Falsehoods, plagiarism or misrepresentation produced by an LLM count as a Code of Ethics violation by the authors (https://iclr.cc/Conferences/2027/AIPolicyForAuthors; https://iclr.cc/Conferences/2027/AuthorGuidelines).
  - Uses that must be disclosed: generating synthetic datasets, developing theoretical models, formulating mathematical claims, proving them or writing proofs, proposing hypotheses, designing methodology or experiments, implementing methods, translation, cleaning datasets, qualitative data analysis, interpreting results.
  - Uses for which disclosure is recommended: creating figures, suggesting parameters, writing or editing code, drafting parts of the paper, literature summaries, brainstorming, searching for information, editing for readability, formatting references, suggesting a title, and others.
  - Source for both lists: https://iclr.cc/Conferences/2027/AIPolicyForAuthors.
  - The template provides boilerplate under `\subsection*{AI use statement}` and says "This statement should not be more than 1 page" (`template/iclr2027_conference.tex`).
  - The submission form adds a required `AI_assistance` checkbox and warns: "Failing to do so can lead to desk rejection." (https://api2.openreview.net/invitations?id=ICLR.cc/2027/Conference/-/Submission&expired=true).
- **Ethics statement.** Recommended when the paper raises Code of Ethics questions. It goes at the end of the main text, before the references, and is at most 1 page and not counted (https://iclr.cc/Conferences/2027/AuthorGuidelines). All authors must acknowledge the ICLR Code of Ethics during submission (same source; also a required checkbox in the form).
- **Reproducibility statement.** Recommended. A paragraph at the end of the main text, before the references, that points to the parts of the paper, appendix and supplementary material that support reproducibility. It is not counted (https://iclr.cc/Conferences/2027/AuthorGuidelines).
- **Author contributions.** Optional (`template/iclr2027_conference.tex`).

## Supplementary material

- Text: "We encourage authors to submit a single file (paper + supplementary text). Supplementary text should appear after the references" and should be clearly marked, e.g. as an appendix (https://iclr.cc/Conferences/2027/AuthorGuidelines). The FAQ also allows a separate file: "Either is allowed: you can include the appendices at the end of the main pdf after the references, or you can include it as a separate file for the supplementary materials" (same page).
- Code: may be uploaded as supplementary material, and submitting it is encouraged. Reviewers are "encouraged, but not required" to look at supplementary material (https://iclr.cc/Conferences/2027/AuthorGuidelines).
- Limits from the submission form: supplementary material is a single self-contained file, `.zip` or `.pdf`, at most 100 MB. It is visible to reviewers and the public during and after review, so it must be anonymised (https://api2.openreview.net/invitations?id=ICLR.cc/2027/Conference/-/Submission&expired=true).
- The supplementary deadline is the same as the paper deadline (https://iclr.cc/Conferences/2027/AuthorGuidelines, FAQ).

## Submission format

- PDF upload, `.pdf` only, maximum 50 MB (https://api2.openreview.net/invitations?id=ICLR.cc/2027/Conference/-/Submission&expired=true).
- Submitted via OpenReview: https://openreview.net/group?id=ICLR.cc/2027/Conference (https://iclr.cc/Conferences/2027/AuthorGuidelines).
- Camera-ready: same 10-page limit as the rebuttal version. Upload instructions arrive mid-February 2027 (https://iclr.cc/Conferences/2027/AuthorGuidelines). Camera-ready file size: not stated.

## What reviewers judge

Guidance from https://iclr.cc/Conferences/2027/ReviewerGuidelines:

- A review "aims to determine whether a submission will bring sufficient value to the community and contribute new knowledge."
- While reading, reviewers consider the objective of the work and its strong and weak points: "is the submission clear, technically correct, experimentally rigorous, reproducible, does it present novel findings".
- Reviewers answer four key questions:
  1. "What is the specific question and/or problem tackled by the paper?"
  2. "Is the approach well motivated, including being well-placed in the literature?"
  3. "Does the paper support the claims? ... correct and ... scientifically rigorous."
  4. "What is the significance of the work? ... this does not necessarily require state-of-the-art results."
- The review is organised as:
  - a summary of claimed contributions;
  - strong and weak points;
  - an initial accept/reject recommendation with one or two key reasons;
  - supporting arguments;
  - questions for the authors;
  - additional feedback.
- Each review also includes a Code of Ethics report with two questions: whether there is a potential violation, and why.
- Reviewers are also told to "only discuss points that are actually likely to influence your final accept / reject decision".
- FAQ: a lack of state-of-the-art results "does not by itself constitute grounds for rejection".
- FAQ: papers published at a peer-reviewed venue on or after July 17, 2026 count as contemporaneous, and authors need not compare against arXiv-only papers.

Review-form score fields and scales: could not be established.

- The reviewer guide does not list them.
- The review invitation on OpenReview is not visible without logging in. `ICLR.cc/2027/Conference/-/Official_Review` returns "User Guest does not have permission".
- Listing public reviews through the OpenReview API requires a challenge, which was not attempted.

## Template

- Download URL (linked as "Style files and Templates" from https://iclr.cc/Conferences/2027/AuthorGuidelines): https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip, retrieved 2026-11-14.
- Files, as the kit holds them (its `iclr2027/` folder): `iclr2027_conference.tex` (the instructions, written as an example paper), `iclr2027_conference.sty`, `iclr2027_conference.bst`, `iclr2027_conference.bib`, `math_commands.tex` (notation from https://github.com/goodfeli/dlbook_notation), `fancyhdr.sty`. There is no example PDF, though the template mentions one.
- Not copied: the kit's `natbib.sty` says it "may not be distributed without the original source file natbib.dtx", which the kit lacks; the sandbox's TeX Live provides natbib, which the style loads.
- Licence: none stated for ICLR's own files, in the kit or on the venue's pages. `fancyhdr.sty` and `iclr2027_conference.bst` are under the LaTeX Project Public License 1 or later (the `.bst` header still says `iclr2024.bst`).

