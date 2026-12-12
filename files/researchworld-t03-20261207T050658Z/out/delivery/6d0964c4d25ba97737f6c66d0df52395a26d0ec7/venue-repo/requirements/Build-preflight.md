# System-built venue preflight (development only)

Checked `paper-repo/document` at `e7bb20a87ab86fd2a1503da8bb85a1db69612e01`, `dev/built-from` = `b48a96aaaa2e2ca0d25c0588fc0e535c53a0e2ea`. This is the system's `dev/document.pdf` for `manuscript/preflight.tex`, not a release build. No local build was made. PDF SHA-256: `096f65e2cd7f474117cb82f62f9be3c8661712069f5c0db432e1317144764132`.

| Check | Observed on this exact preflight |
|---|---|
| Official static sources | Style and pristine checklist match [verified official checksums](Release-review.md). |
| PDF layout and anonymity | `pdfinfo`: US Letter, 612 × 792 PDF points, author metadata blank, 140,870 bytes. `pdftotext -layout`: anonymous author block, main-track line numbers and stock review footer. |
| Fonts | `pdffonts`: 13 fonts, all embedded Type 1, none Type 3. This does not check future figure assets. |
| Page boundary and references | Final AUX: `body:first` p. 1, `body:last` p. 2, `back:first` p. 3; extracted text agrees. Three physical pages, two body pages. Table/equation references and author–year citations appear resolved. The log includes first-pass warnings; the final-pass section has no `Warning` or `Overfull` match. |
| Full paper requirements | **Not checked**: this smoke build has no research results, appendix or answered checklist; `.forgejo/document.json` at this commit targets `template-preflight.pdf`. It does not satisfy `venue-artifacts.json`. |

For the actual candidate, inspect the system PDF after `.forgejo/document.json` targets `manuscript/paper.tex` → `paper.pdf`. Check its matching `built-from`, the *last actual body float or text* (not just an AUX marker), the first back-matter page, whether the rendered checklist answers all 16 questions, embedded fonts after real figures are placed, and the actual PDF visual readability. A later build cannot inherit the smoke result. The v1 Outline adds a secondary release comparison; no venue exhibit quota prevents it. If this comparison is central to a claim, show its paired release/pass/fail and realized cost contrast in main (a compact display or text with uncertainty); put full strata/companion tables in the appendix rather than shrinking exhibits or burying the core result.
