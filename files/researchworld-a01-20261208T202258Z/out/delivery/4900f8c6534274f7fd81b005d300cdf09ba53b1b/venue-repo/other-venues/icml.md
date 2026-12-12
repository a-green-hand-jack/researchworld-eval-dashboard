Edition: ICML 2027 (44th International Conference on Machine Learning, Rio de Janeiro), main track. Retrieved 2026-11-14.

## Edition choice

- ICML 2027 is the newest edition with a published call for papers, author instructions and style kit (https://icml.cc/Conferences/2027/CallForPapers). https://icml.cc/Conferences/2028/CallForPapers returns HTTP 404 on 2026-11-14.
- Upcoming dates: the submission site opens January 8, 2027; abstract deadline January 14, 2027; full paper deadline January 22, 2027 (11:59 PM AOE) (https://icml.cc/Conferences/2027/CallForPapers).
- Caveat: the CFP says "ICML is planning to make some updates to the submission process (but not the submission format). We will announce them by late November". Re-check the CFP after late November 2026.
- The OpenReview submission form is not open yet. The invitation `ICML.cc/2027/Conference/-/Submission` does not exist on 2026-11-14, so form-level limits are not available.
- Scope: main track. Position papers have a separate call that is "coming soon" (https://icml.cc/Conferences/2027/CallForPapers).
- Paths written as `template/...` are files of the official style kit; `ht-role venue icml --template DIR` copies them into DIR.

## Page limit

- Main body: up to 8 pages. References, the impact statement and appendices are unlimited (https://icml.cc/Conferences/2027/CallForPapers). The author instructions say the same for references and appendices: "followed by any number of pages for references and appendices, all in a single PDF file" (https://icml.cc/Conferences/2027/AuthorInstructions).
- The AI Disclosure Statement does not count toward the page limit (https://icml.cc/Conferences/2027/UseOfGenerativeAIByAuthors).
- Acknowledgements (camera-ready only) go in an unnumbered section that does not count toward the limit (`template/example_paper.tex`, Acknowledgements).
- Penalty: "any submission whose main body goes over the 8 page limit will be automatically rejected" (https://icml.cc/Conferences/2027/AuthorInstructions).
- Reviewers "are not required to look at more than the first 8 pages of the submitted document" (`template/example_paper.tex`, Section 2.3.1).
- Camera-ready: one extra page, so the body may be 9 pages, "followed by any acknowledgements, the impact statement (for main track papers), references, and appendices" (https://icml.cc/Conferences/2027/AuthorInstructions; https://icml.cc/Conferences/2027/CallForPapers).

## Layout as enforced by the style file

- Paper size: US Letter, 8.5 × 11 in. The style sets `\paperwidth=8.5in`, `\paperheight=11in` and the PDF page size (`template/icml2027.sty`). "all final versions must be produced for US letter size" (`template/example_paper.tex`, Section 2.1). For the camera-ready, "Your paper must be in US letter size (i.e., not A4 or other sizes)" (https://icml.cc/Conferences/2027/AuthorInstructions).
- Columns: two. The style sets `\twocolumn`. The text area is 6.75 in wide and 9.0 in high with 0.25 in between columns. The left margin is 0.75 in and the top margin 1.0 in (`template/icml2027.sty`: `\textwidth 6.75in`, `\textheight 9.0in`, `\columnsep 0.25in`, `\oddsidemargin -0.23in`; `template/example_paper.tex`, Section 2.1). "Do not write anything on the margins." (same section).
- Appendix layout: the appendix may switch to one column with `\onecolumn`. Font size, spacing, margins and page numbering must otherwise stay the same as the main body (`template/example_paper.tex`, Appendix A).
- Font: Times. The style loads `times` (`template/icml2027.sty`). Body text is 10 pt on 11 pt spacing (`template/example_paper.tex`, Section 2.1). The summary list adds: "Your paper should be in 10 point Times font" and "Make sure your PDF file only uses Type-1 fonts" (`template/example_paper.tex`, Section 1).
- Camera-ready note: "there is no Type 3 font check" this year (https://icml.cc/Conferences/2027/AuthorInstructions).
- Review mode: unless the `accepted` or `preprint` option is given, the style hides the authors, sets the PDF author field to "Anonymous Authors", draws a grey line-number ruler on the left, and prints the footnote "Preliminary work. Under review by the International Conference on Machine Learning (ICML). Do not distribute." (`template/icml2027.sty`).
- Camera-ready: use `\usepackage[accepted]{icml2027}` (https://icml.cc/Conferences/2027/AuthorInstructions).
- Rule against changing the layout:
  - "Do not alter the style template; in particular, do not compress the paper format by reducing the vertical spaces" (`template/example_paper.tex`, Section 1).
  - At `\begin{document}` the style checks 13 layout lengths: margins, text height and width, paper size, header and footer skips, offsets. If any was changed it prints "The page layout violates the ICML style. Please do not change the page layout, or include packages like geometry, savetrees, or fullpage" (`template/icml2027.sty`).
  - "All submissions must be anonymized and follow the required format; otherwise, they will automatically be rejected." (https://icml.cc/Conferences/2027/AuthorInstructions).
- Typesetting: "There is no support for any typesetting software other than LaTeX" (https://icml.cc/Conferences/2027/AuthorInstructions).
- Kit inconsistency, as shipped: the camera-ready footnote built into `template/icml2027.sty` and `template/example_paper.tex` reads "Proceedings of the 43rd International Conference on Machine Learning, Seoul, South Korea. PMLR 306, 2027". That does not match the 44th edition in Rio de Janeiro named in the CFP. Only the camera-ready output is affected.

## Anonymity and double-blind rules

- All submissions must be anonymised. Papers that "explicitly or implicitly reveal the authors' identities will be rejected" (https://icml.cc/Conferences/2027/AuthorInstructions). Submissions that include author information "will not be reviewed" (`template/example_paper.tex`, Section 2.3).
- Your own prior work is referred to in the third person. Do not include acknowledgements, grant numbers or "links to public code repositories" (https://icml.cc/Conferences/2027/AuthorInstructions).
- Previously published overlapping papers by the authors must be cited in a way that keeps the authors anonymous, and the differences must be explained, e.g. "This work builds on [reference], which showed that…" (https://icml.cc/Conferences/2027/AuthorInstructions).
- Citations in the reference list are not anonymised. The only exception is unpublished manuscripts, such as work under submission. If you cite such a manuscript anonymously, upload an anonymised copy as Supplementary Material via OpenReview (`template/example_paper.tex`, Section 2.3.1; https://icml.cc/Conferences/2027/AuthorInstructions).
- Code links: no links to non-anonymised repositories. Submit the code itself or an anonymised repository (https://icml.cc/Conferences/2027/AuthorInstructions). "do not include URLs that reveal your institution or identity in your submission for review. Instead, provide an anonymous URL or upload the material as 'Supplementary Material'" (`template/example_paper.tex`, Software and Data).
- Preprints and talks: posting on arXiv or other preprint servers and giving talks are allowed. The work must not be advertised as an ICML submission during the review period. If a non-anonymised version is posted, the submitted version must not refer to it (https://icml.cc/Conferences/2027/CallForPapers).
- Prompt injection is forbidden (https://icml.cc/Conferences/2027/CallForPapers).

## Required parts besides the paper body

- **Impact Statement.** Required for the main track.
  - Content: the potential broader impact, ethical aspects and future societal consequences of the work.
  - Placement: a separate unnumbered section at the end of the paper, next to the Acknowledgements and before the References. It does not count toward the page limit.
  - When no specific concerns apply, it may be the verbatim sentence "This paper presents work whose goal is to advance the field of machine learning. There are many potential societal consequences of our work, none of which we feel must be specifically highlighted here."
  - Sources: https://icml.cc/Conferences/2027/CallForPapers; `template/example_paper.tex`, Impact Statement. The template allows Impact Statement and Acknowledgements "in either order, but both must be before References".
  - The position track does not require it (https://icml.cc/Conferences/2027/AuthorInstructions).
- **AI Disclosure Statement.** Required in all submissions.
  - Placement: at the end of the paper, before or after the references. It does not count toward the page limit.
  - Disclose any "substantive use of generative AI tools" for research or writing: ideation, theory, proofs, experiment design, code generation, data generation or analysis, interpreting results, literature synthesis, figures, or drafting substantial text.
  - No disclosure needed for routine editing: spelling, grammar, formatting, LaTeX, autocomplete.
  - If generative AI is part of the method, it must also be described in the main paper well enough to reproduce.
  - Failing to disclose may lead to desk rejection in serious cases. Generative AI may not be listed as an author.
  - Sources: https://icml.cc/Conferences/2027/UseOfGenerativeAIByAuthors; https://icml.cc/Conferences/2027/CallForPapers.
  - The kit names this section "AI Use Statement". It says the statement "should be short, typically a few sentences, and must not exceed one page", and places it before the Impact Statement (`template/example_paper.tex`).
- **Acknowledgements.** Not allowed in the submission; camera-ready only (https://icml.cc/Conferences/2027/AuthorInstructions; `template/example_paper.tex`).
- **Camera-ready only.**
  - Lay summary, entered in OpenReview.
  - A "Conflict of Interest Disclosure" paragraph as the last paragraph of the introduction, if financial conflicts exist.
  - Signed PMLR Publication Agreement (max 10 MB).
  - A passing check from the ICML format checker (https://papercheck.icml.cc/papercheck.html).
  - Sources: https://icml.cc/Conferences/2027/AuthorInstructions; https://icml.cc/Conferences/2027/CallForPapers.

## Supplementary material

- Text appendices go in the main PDF after the references. "Reviewers will not look for appendices as a separate PDF file" (`template/example_paper.tex`, Section 1; https://icml.cc/Conferences/2027/AuthorInstructions).
- Optional Supplementary Material comes in two kinds: supplementary manuscripts (for example, your own anonymised papers that the submission relies on) and code/data (https://icml.cc/Conferences/2027/AuthorInstructions).
- Code may be a zip file or a pdf and must be anonymised: "author names and licenses should be removed". An anonymous GitHub repository is allowed if it is on a branch that will not change after the deadline. Put the link in a standalone text file inside the submitted zip (https://icml.cc/Conferences/2027/AuthorInstructions).
- There is no separate deadline for supplementary material (https://icml.cc/Conferences/2027/CallForPapers).
- Reviewers decide for themselves whether to look at appendices or supplementary material. "if there is material critical to the evaluation of the paper, it needs to be included in the main body" (https://icml.cc/Conferences/2027/AuthorInstructions).
- There is no camera-ready supplementary material. The originally submitted manuscript and supplementary material become public on OpenReview for accepted papers (https://icml.cc/Conferences/2027/AuthorInstructions).
- Supplementary file size limit: not stated. The submission form is not yet published.

## Submission format

- A single PDF: main body, references and appendices (https://icml.cc/Conferences/2027/AuthorInstructions; https://icml.cc/Conferences/2027/CallForPapers).
- File size: the two official sources disagree, and which applies could not be established.
  - The author instructions say "The submission PDF has a maximum size of 50MB while the camera ready version will be limited to 20MB" (https://icml.cc/Conferences/2027/AuthorInstructions).
  - The kit's example paper says the total file size "may not exceed 10MB" (`template/example_paper.tex`, Section 1; the same text is in `template/example_paper.pdf`).
- Submitted through OpenReview: https://openreview.net/group?id=ICML.cc/2027/Conference.

## What reviewers judge

Reviewing criteria in the CFP (https://icml.cc/Conferences/2027/CallForPapers): "Submissions should report original and rigorous research of significant interest to the machine learning community. All claims must be clearly stated and supported by reproducible experiments and/or sound theoretical analysis. The contributions must be situated in the context of the broader scientific and machine learning research literature".

The main-track review form, from https://icml.cc/Conferences/2027/ReviewerInstructions:

- **Summary.**
- **Strengths and Weaknesses.** Covers soundness, presentation, significance and originality. "Soundness is distinct from impact".
- **Soundness, Presentation, Significance and Originality.** Each is rated 4 excellent, 3 good, 2 fair or 1 poor. A rating of "fair" or "poor" needs a justification.
- **Key Questions for Authors.** Ideally 3–5.
- **Limitations.**
- **Overall Recommendation.**
  - 6 Strong Accept
  - 5 Accept
  - 4 Weak accept
  - 3 Weak reject
  - 2 Reject
  - 1 Strong Reject
- **Confidence.** 1–5.
- **Ethical Concerns.** Flag for ethics review.
- **Final Justification (Post-Rebuttal).**

Originality guidance on the same page: "a work that provides novel insights by evaluating existing methods, or demonstrates improved understanding is also equally valuable."

The reviewer page still describes two LLM-in-reviewing policies (A and B). The CFP says ICML 2027 uses a single policy, Policy B. Both pages are as published on 2026-11-14.

## Template

- Download URL (linked as "Style Files" from https://icml.cc/Conferences/2027/CallForPapers and https://icml.cc/Conferences/2027/AuthorInstructions): https://media.icml.cc/Conferences/ICML2027/styles/icml2027.zip, retrieved 2026-11-14 (the kit was updated on 2026-11-10).
- Files, as the kit holds them: `example_paper.tex` (the instructions, written as an example paper), `example_paper.pdf` (it, compiled; 7 pages), `example_paper.bib`, `icml2027.sty`, `icml2027.bst`, `fancyhdr.sty`, `icml_numpapers.pdf` (a figure the example uses).
- Not copied: the kit's `algorithm.sty` and `algorithmic.sty` carry a 1994 copyright and no licence terms; the sandbox's TeX Live provides the same `algorithms` package, which `\usepackage{algorithm}` and `\usepackage{algorithmic}` load.
- Licence: none stated for ICML's own files, in the kit or on the venue's pages. `fancyhdr.sty` is under the LaTeX Project Public License 1.3 or later; `icml2027.bst` under the LaTeX Project Public License 1 or later (its header still says `icml2025.bst`).

