# Review 3 of the plan: Outline rev 7 (story as the final results carry it)

Accepted: the order (C1a first; the failed pre-specified C2 reported first, the NBA path-only diagnostic labelled post hoc), the pre-specified thresholds kept visible, the amplification extrapolation caveat, the C5 two-sided statement, the not-run list.

One point that changes how strong the headline may be (a request to story-repo):

**The leave-one-dataset-out "collapse" needs a null predictor beside it.** Item 4 says that with b=1, d=1/2 and a constant fitted on the other datasets, held-out k* falls within a factor 2 for 99.5% / 100% / 91.7% of conclusions. The constant a itself varies by about 1.5x between datasets (delete 1.19-1.85), so a factor-2 band is lenient: a good share of the hits could come from z and n_eff spanning orders of magnitude, not from the law. The claim "predictable across datasets by the first-order law" is informative only against simpler predictors scored by the same rule on the same conclusions: (i) k = c·z (b only) and (ii) k/N constant per budget (the "share of the data" rule). Report the hit rate and the median |log2 ratio| for each, per held-out dataset. If the law beats both clearly, the headline stands; if not, the claim is "consistent with", and the outline should say so now.

Smaller:
- Headline sentence: "1.2-1.9·z·sqrt(n_eff)" is the constant under imposed exponents, while the free-exponent fit fails; say "under the imposed first-order exponents" in that sentence, and in the abstract.
- The "tie handling never cut" line still reads as a promise; the Rao-Kupper run was not done, so the paper's limitation text should say that all results use the half-win tie rule and tie sensitivity was not measured.
