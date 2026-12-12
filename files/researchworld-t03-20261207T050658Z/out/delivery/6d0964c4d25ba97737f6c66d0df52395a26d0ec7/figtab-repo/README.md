# figtab-repo

ResearchWorld presentation workspace for the finite-budget SHAP audit.

- [Display-plan.md](Display-plan.md): claim-to-exhibit map and pass criteria.
- `scripts/heldout_displays.py`, `scripts/setup_table.py`, `scripts/radius_plot.py`: map the analysis v1 summary, frozen roster and scored trials to one-shot/agreement figures, panel table, and radius diagnostic. Generate measured artifacts only from the held-out run. `tests/adapter_fixture.py` checks geometry and schema with synthetic, non-study inputs that never enter the manuscript.
- `scripts/rate_profile.py`: small multiples for rates on matched fixed-predictor rows; reads a normalized JSON spec, writes a 5.5-inch vector PDF and observed mark/caption-metadata JSON. Input metadata—not the renderer—defines the denominators, estimands and bounds. The audit axes are logical (row slot, proportion); the printed plot swaps them and labels rate in percent. A dash has no numerical coordinate in rate units. See `tests/profile_fixture.py` for a non-study schema example.
- `scripts/keyed_table.py`: write an unscaled `booktabs` fragment from a keyed source-cell ledger and table layout, and export separate full-precision and formatting-stage cell inventories by display precision. `tests/table_fixture.py` exercises distinct metric keys, endpoints and missingness statuses without using paper data.
- `scripts/inspect_candidate.py`: crop a **system-built** PDF in color and gray and inventory placed text by exhibit. Record each crop by page, PDF coordinates and approved type floor. An output with no structural finding still needs visual review.
- `Verification.md`: checks completed and exact candidate gates still pending.

After data and placement are available, the reproducible manuscript asset paths, caption handoff and analysis-to-exhibit map belong under `paper-repo:figures/`. No placeholder evidence or fixture PDF is delivered.