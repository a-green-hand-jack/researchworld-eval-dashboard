# Display placement audit

Audited the system-built `paper-repo:document` artifact `dev/document.pdf` from source revision `331a0112eb3eadf4e036b59677da4cfcf1f0e4a2`. No independent LaTeX build was used. The NeurIPS 2026 paper uses the 5.5-inch text column, and our placed figure-label floor is 8 TeX pt (a delivery target, not a separate venue rule).

| Vector asset | PDF page | PDF content matches source | Applied scale | Smallest placed label (TeX pt) |
|---|---:|---|---:|---:|
| `native_audit.pdf` | 5 | yes | 1.0000 | 9.034 |
| `matched_audit.pdf` | 6 | yes | 1.0000 | 9.034 |
| `native_random.pdf` | 7 | yes | 1.0000 | 9.034 |
| `matched_clean.pdf` | 14 | yes | 1.0000 | 9.034 |
| `matched_balanced.pdf` | 14 | yes | 1.0000 | 9.034 |
| `discordance_random.pdf` | 15 | yes | 1.0000 | 9.034 |

All placed table text is unscaled; sampled header sizes are 10.00 TeX pt in the main and appendix tables, including the two Monte Carlo count tables. Visual checks at page width and in grayscale showed distinct zero/proof/witness marks and readable axes and captions with no clipping or overlap. The fitted-edit MC figure uses a shared MT scale with separate Arena scale, as described in its caption; the A/B/C display uses a single common scale. The system log has no overfull box warnings, and `pdffonts` reports embedded Type 1 and CID TrueType fonts, with no Type 3. References begin on p. 9. The count tables retain observed zero-event intervals even where a mathematical certificate sets the true probability to zero; note the separate audit column.

From the audited source revision, the measurement command was:

```sh
python figures/check_sizes.py --document "$SYSTEM_PDF" --min-tex-pt 8 \
    figures/{native_audit,matched_audit,native_random,matched_clean,matched_balanced,discordance_random}.pdf
pdffonts "$SYSTEM_PDF"
```

The audit applies to that built-from version; post-layout changes should be rechecked against the relevant system PDF.
