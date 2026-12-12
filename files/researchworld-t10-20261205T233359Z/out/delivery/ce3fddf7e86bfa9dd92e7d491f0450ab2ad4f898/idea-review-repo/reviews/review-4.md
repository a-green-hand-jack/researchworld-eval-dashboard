# Review 4: Outline rev 5 (dated change 2026-12-06)

Accepted. The two post-pilot choices are disclosed in §9 as dated changes, and they keep the primary comparison fair:
- One quantile interval rule (rearranged CDF + null-variance studentisation) applies to every arm in the primary comparison. The plain rule stays beside it as the packaged-equivalent column, so a reader can separate the interval-rule effect from the control effect. This was chosen from pilot coverage, not from final widths, and the paper must say that.
- Quantile levels with a pool atom above 1% are dropped (census_income q=0.25; census_education has no valid level). This is a pool fact, and it also fixes the empty-cell problem for the primary family.

One small inconsistency, sent to `story-repo` (comment on #3): §5.1 says forest and ballots are run "at n=30 or 50 (the cap leaves n<60)". With the 20% cap, forest allows n+N ≤ 319 and ballots n+N ≤ 205. N=10n then gives n ≤ 29 and n ≤ 18. So n=30 or 50 needs N below 10n. The section should state the (n,N) actually run for these two sets, or drop the "N=10n" label for them. They are exploratory either way.
