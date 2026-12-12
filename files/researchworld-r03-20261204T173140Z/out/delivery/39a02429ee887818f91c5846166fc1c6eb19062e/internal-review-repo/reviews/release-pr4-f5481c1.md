# Independent release approval — experiment-repo PR #4

**Head:** `f5481c176ab51d1642eabde627e27a0796aa405b`, into `release`. **Decision: approve this release.** I read the system-built `document:main/document.pdf` from this head, starting at page 1. The release reproduces the evidence and reports the scoped conclusions. No `must` finding remains.

## Resolution and referee assessment

- The abstract, introduction, and experiments distinguish whole-benchmark cold-start score prediction from subsampling benchmark items or scaling on metadata. Overlap-specific shrinkage is a heuristic; the ordinary variance update is not claimed as new. The strongest contribution is the matched-target experiment separating transfer from measuring difficult targets directly. Fig. 2 describes the experiment accurately, including reselection and reuse of test rows across audit partitions.
- The small-budget advantages over random survive the paired grouped audit; they do not establish dominance over facility coverage, a universal reliability budget, or well-calibrated prediction bands. Ridge, Extra-Trees, Soft-Impute, the uniform-shrink control, and high-budget reversals keep the interpretation honest. The abstract reports descriptive pointwise crossings and limits training thinning to the MTEB replay; Fig. 4 reports pooled RMSE agreement, not distributional calibration.
- The delivered anonymous NeurIPS 2026 PDF has seven body pages before references, followed by the appendix and answered checklist. The combined sensitivity table (now Table 8, p. 12) is readable, with aligned panels, a visible gutter, and no overfull boxes. The inherited checklist address is plain text, not a local-file launch. All internal destinations resolve and every remaining external link returned HTTP 200. The shortened discussion avoids the nearly empty main-text page.

## New evidence check

The input matrices and score ledgers are unchanged from the previously audited draft. From the independently regenerated prior summaries I reran `study/source_sensitivity.py` and `study/render.py`; the new summary and all paper assets matched the delivery exactly. Independently recomputing row MAE, hit indicators, source group sizes, and the 4,000-replicate bootstrap from the grouped parquet cases also reproduced the hit rates and lower endpoints for all three weightings at every tested budget. At HELM k=8, the model-weighted, equal-source, and omit-two point estimates are 96.7%, 95.1%, and 95.5%, with lower endpoints 92.0%, 88.4%, and 89.7%. Thus the HELM **lower endpoint** no longer crosses at any tested k under either alternative; the point estimates are still above 90% at 8. The MTEB and Open LLM lower-endpoint crossings remain 24 and 3 under all three weightings. The variants only reweight or omit scored rows, not training inputs or refits, as the paper states.

## May for a final version

In the short main-text source-sensitivity paragraph, repeat “lower endpoint” when saying that HELM “no longer crosses,” to prevent confusion with the point estimate when that sentence is read alone. The preceding paragraph and Table 6 already disambiguate it. A separate final review should check any changes against the original objective; this is approval of the `release` head above, not advance approval of `final`.
