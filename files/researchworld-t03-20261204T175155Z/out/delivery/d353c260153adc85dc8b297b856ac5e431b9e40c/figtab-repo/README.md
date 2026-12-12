# Presentation for the one-run SHAP audit

`figtab/` mirrors the presentation paths owned in `paper-repo`. The experiment role owns the statistical outputs; presentation code reads them and renders the evidence without refitting models or recomputing uncertainty. The paper role owns float placement and captions.

## Exhibit design

- **Primary**: compare one-run joint success against the declared 95% operating criterion at the measured work caps. Use one panel per dataset and fitted model, with the same probability scale and a redundant color/line/marker encoding for estimators. Show the case-clustered interval at each observed cap; connecting lines are visual guides, not estimates between caps. Retain measured work, configuration coverage, and the separate signed-reason and vector criteria in the associated tables. Do not call the 95% operating line a confidence level, or treat crossing it as a resolved finding when the interval still spans it.
- **Agreement**: distinguish the coverage of identical signed reasons over repeat pairs from the exact-reference error rate *within* those agreements. Show integer counts and interval bounds so a small or empty conditional denominator is not concealed. A same-game agreement is not evidence about another background or the validity of the model.
- **Context and mechanisms**: report dataset/model context, measured CPU timing and row charges without implying a wall-clock service guarantee. Scope gap strata and tie-tolerant outcomes to retrospective diagnostics. Show equal-work differences with paired intervals, if applicable to the measured spending; exact background-panel comparisons represent a changed target, not seed noise. Final exhibit selection depends on complete experimental results.

The use of shared axes and consistent estimator styles follows Figure 3 in the supplied Musco & Witter (ICLR 2025, [arXiv:2410.01917](https://arxiv.org/pdf/2410.01917)); unlike that plot's run quartiles, the intervals here will represent uncertainty over held-out cases. There are no research figures or numbers in this preparatory revision.

## Legibility checks

Render vector PDFs at the NeurIPS single-column width (5.5 in = 396 PDF bp), with embedded TrueType fonts and ordinary labels at least 8 PDF bp at placement. Use natural-width LaTeX tables, not shrink-to-fit. `figtab/tools/check_pdf_type.py` can check an exhibit PDF scaled to placement, or a selected table/figure region of the system-built paper. The region is in PDF points relative to the page's top left. This is a font-size check, not a clipping, collision, or grayscale check; review those visually in the system-built paper.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s figtab/tests -v
python3 figtab/tools/check_pdf_type.py --help
```

The tests use text-only fixtures and were run with Matplotlib 3.11.2, PyMuPDF 1.28.2, and Poppler `pdffonts` 22.12.0.
