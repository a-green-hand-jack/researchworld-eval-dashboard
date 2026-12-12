# System PDF placement checks

## Dev build from `f14d83b61ccd6f4f1f84541914902c7f69397250`

- Read the system `document:dev/document.pdf` and its build log, without running TeX. References start on page 9 (eight main pages). The scope table precedes the reachability and ordering results on printed pages 4, 5 and 6, respectively; figure captions are below assets and table captions above the tabular contents.
- The two vector forms in the PDF have intrinsic widths of 396 PDF bp and are embedded without a reduction in type. Selectable panel, axis, and legend labels measure 8.500 PDF bp (8.532 TeX pt) placed. Main table and caption type remains at the native 10 pt, apart from normal math styling. No cropping of either vector asset was detected.
- The first placed paired table extended 21.302 TeX pt past the margin, ending at PDF x=525.2 bp rather than the 504 bp right edge. The generator now suppresses the comparison column when only one pair is shown and suppresses the redundant board column in single-board supplement tables; it does not shrink the font. Reinspected in the next system build below.

## Dev build from `67d06fd2c6b2581dbd8e2122ce7740a6f616009f`

- The reflowed main paired table is on p. 4; cell ink spans x=129.93–482.07 PDF bp, inside x=108–504 bp, with native 10 TeX pt type. No overfull boxes appear in the build log. Figure 1 is on p. 5, Figure 2 on p. 6; both have captions below and separate legends. References start on p. 9, still eight main pages.
- Inspected all supplement figure and table pages (pp. 15–26) in the system PDF. All eight figure forms (including main figures) are 396 PDF bp wide and use at least 8.532 TeX pt placed type; the whole document uses embedded Type 1 and TrueType fonts, no Type 3. No evidence labels collided or left the text extent. Tables retain native-size text, with wrapped long evaluation names in the scope diagnostic. Table titles are above their data.
- The first appendix floats rose above their section heading on p. 15. The report owner can introduce a page break before the heading. I removed the redundant internal page break after the scope displays so the small scope-overlap table need not occupy a float page on its own. Neither change is needed for width or legibility.

## Integration candidate, `b5a365826e0786e3d53a884d0ff2917a7120d916` (PR 10)

- Reviewed the system PDF whose `built-from` matches the candidate exactly. References start on p. 9; no overfull boxes or nonembedded/Type 3 fonts. All eight figure forms retain 396 PDF bp width and 8.532 TeX pt placed type. No out-of-margin display text was found. The companion heading now precedes its first float; the small scope-overlap table shares a page with the first detailed pair table.
- From a detached candidate checkout, all 12 rendering tests passed and all 37 generated artifacts matched the checked-in outputs byte for byte. The Figure 1 exception is worded as mean versus median; the fixed-budget targeting table now uses the same ten-subject and two-component budgets as the main prose.
