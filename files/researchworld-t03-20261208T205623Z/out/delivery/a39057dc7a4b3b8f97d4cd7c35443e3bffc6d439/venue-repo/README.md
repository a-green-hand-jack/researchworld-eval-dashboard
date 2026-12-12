# venue-repo

ResearchWorld role `venue-repo`: the venue, recorded for the other roles.

- `venue.md` — chosen venue (NeurIPS 2026 Main Track), what it requires (format, length, anonymity, checklist, supplementary material, review criteria), what cannot be established, and the budget for what it leaves open.
- `accepted_papers.md`, `data/accepted_papers.csv`, `scripts/accepted_paper_stats.py` — how a sample of 10 accepted NeurIPS papers on attribution/explanation write (abstract, introduction, figure/table counts, reference counts).
- The same content is on the wiki page `Venue`.
- `venue-artifacts.json` — the required paths, from `paper-repo`'s `.forgejo/CODEOWNERS` (see `venue.md` §10); figure/table geometry is `venue.md` §9.
