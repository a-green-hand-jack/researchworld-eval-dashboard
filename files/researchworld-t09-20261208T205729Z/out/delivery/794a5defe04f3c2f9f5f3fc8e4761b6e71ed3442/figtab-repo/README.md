# figtab-repo: figures and tables

- `figtab/style.py`: venue geometry (`FIGTAB_VENUE`), palette (one colour per design), minimum-type check.
- `figtab/fig1_concept.py`: Fig 1, computed from a small SBM generator (illustrative; parameters in `figures/fig1_concept.json`). `python3 -I figtab/fig1_concept.py figures/fig1_concept.pdf` (seconds).
- Figures 2-5 and Tables 1-3: generators are added when `experiment-repo` delivers the result table (see `commitment.md`); none is drawn from stand-in numbers.

Delivery layout: `paper-repo`'s CODEOWNERS gives this role `figures/.*`, so figures (`figures/*.pdf`) and table fragments (`figures/tables/*.tex`) both live under `figures/`. Venue: NeurIPS 2026 (9 content pages including floats), 5.5in text width, 7pt minimum type (venue-repo#2 via story's Outline).

## Generators (read `experiment-repo` results/raw/<EXP>/*.csv.gz)
- `figtab/load.py`: loader + per-cell summary (bias, sd, RMSE; SE and t-interval over graph-draw means; NaN replications counted).
- `figtab/fig2_bias_projection.py RESULTS_ROOT OUT.pdf`: Fig 2 (H3), reads `h3`. Pipeline tested only on a scratch run (G=2, R=8) that is not delivered; no delivered figure uses it. Final `figures/fig2_*.pdf` is produced only from `experiment-repo`'s full `h3` run.

## Generators added
- `figtab/h1.py` (appendix H1 figure, Table 1 H1 block; delivered), `figtab/fig2_bias_projection.py` (Fig 2 a/b from `h3`, c from `h3n`), `figtab/fig3_learners.py` (Fig 3 from `h4`), `figtab/fig4_design.py` (Fig 4 from `h2`). Fig 2-4 are not delivered until their full runs exist; the layouts were tested only on scratch pilots (G=2, R=6) kept outside the repo, never delivered.
