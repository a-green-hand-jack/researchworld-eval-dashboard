# How accepted papers of this audience are written

Sample: 11 main-track papers on evaluation methodology, ranking and social choice for ML, accepted at ICML, ICLR or NeurIPS
(`sample.csv`: acceptance checked from the OpenReview venue field, the "Published as a conference paper" stamp, the PMLR
proceedings or OpenAlex's proceedings location, one per row). They were chosen from what the search sources returned for neutral
queries (ranking, evaluation statistics, contamination, social choice), not from the task's forbidden material; no paper that
studies leaderboard aggregation together with targeted training was searched for, opened or read.

Method: PDFs downloaded to `$ROOT/pdf/` (arXiv latest version, except recht = PMLR PDF); `tools/stats.py` extracts text and
counts captions, `tools/loose.py` lists main-text figure/table numbers (main = up to the page where the reference list starts),
`tools/refs.py` counts reference entries. Run as `ROOT=/some/dir python3 -I tools/stats.py` etc. Intro word counts include any text
inside the intro (captions, bullet lists); reference counts are within about +/-3 of a hand count. arXiv versions are often longer than the
camera-ready main text, so main-text figure/table counts here are upper bounds for the venue's page budget.

Summary (n = 11; min / median / max):

| quantity | min | median | max |
|---|---|---|---|
| abstract words | 128 | 177 | 279 |
| introduction words | 461 | 869 | 1489 |
| main-text figures | 0 (theory paper) | 5 | 12 |
| main-text tables | 0 | 1 | 5 |
| references | 32 | 51 | 116 |

Observations (read from the first pages of the same PDFs, 11 papers): the abstract is one paragraph (128-279 words); an explicit
contribution list ("we make the following contributions", bullets or numbered) closes the introduction in 4 of 11 (arena, mcq, oren,
statrank; elo summarises its contributions in prose; the remaining papers state them inline); a headline Figure 1 sits on page 1 or 2
in 8 of the 10 papers that have figures (statrank first shows one on page 8; the Fig. 1 of mmlu was not matched by the script; the theory paper axioms has none);
after the main text (reference list included) the PDFs run 3-26 further pages (median 14: appendices with extra datasets, full
tables, derivations, prompts) -- these are arXiv versions, which can be longer than the camera-ready.
