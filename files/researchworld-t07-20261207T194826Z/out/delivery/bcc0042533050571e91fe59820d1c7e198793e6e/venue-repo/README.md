# venue-repo

ResearchWorld venue role. The objective is delivered in **NeurIPS 2026 Main Track anonymous submission format**, not submitted to the conference.

- [`VENUE.md`](VENUE.md) — official rules, review criteria, and production/reproducibility handoffs.
- [`ACCEPTED.md`](ACCEPTED.md) — measured examples of abstract/introduction structure, figures, tables, citations and appendix length; suggested paper budget. `audit/measure.py` reproduces the counts from the cited PDFs.
- [`template/`](template/) — untouched official LaTeX example, style and checklist; hashes in `VENUE.md`.
- [`venue-artifacts.json`](venue-artifacts.json) — required agreed source paths. The system builds the version PDF at the separate output declared by `paper-repo`.
- [`audit/DEV-PROOF.md`](audit/DEV-PROOF.md) and [`audit/PR-8.md`](audit/PR-8.md) — pre-exhibit and integration venue checks of pinned system PDFs, not release sign-offs.