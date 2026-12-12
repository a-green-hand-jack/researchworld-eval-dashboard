# Placed evidence check

Inspected the system's `paper-repo:document` artifact `dev/document.pdf`, with `dev/built-from` = `b4891e42c5c335965acb26ec368767bab647709e`. No independent manuscript build was made and no manuscript PDF is committed here.

- US Letter; main content occupies pp. 1–8 and references begin on p. 9. Main Table 1, Figure 1 with paired Table 2, and Figure 2 appear on pp. 4, 5, and 6 respectively. Legends, integer budget endpoints, cap headings, denominators, step separation and inverse count annotations remain legible at placement. Labels and caption/body text do not overlap or clip.
- PyMuPDF extraction of placed DejaVu figure spans on pp. 5, 6, 13 and 14 finds minimum 9.034 TeX pt (9 bp); the figures retain the declared 5.5-inch width. Native table body and caption text are nominal 10 pt. No asset is resized below the eight-point readability target.
- The secondary tables (Tables 9–18, pp. 17–23) are populated, unscaled, with distinct headers and captions. Checked visually at column width, including explicit Monte Carlo intervals for support controls, finite versus reachability outcomes, and scale/roster/omission settings. System build log reports no `Overfull` boxes for this revision.
- `pdffonts` lists only embedded Type 1 and CID TrueType. The bitmap `ectt1000` issue from the earlier system PDF is resolved by the report owner's scalable T1 Courier change; no change to figure fonts was needed.

The analysis and report owners control the interpretation and float placement. This check is specific to the named source revision; repeat placement checks on any version whose figure/table layout changes.
