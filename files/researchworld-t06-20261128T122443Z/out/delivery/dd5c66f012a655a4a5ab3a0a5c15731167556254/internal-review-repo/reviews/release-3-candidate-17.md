# Review of release-3 candidate paper-repo#17: request changes (premature)

Head `a5f819f` (`main`), base `release` at `fb4dbb7`. The PR changes no file: `main` is still the tree I approved as release-2. The description says the PR carries the reproduction deliverable, but that content is in `dev` at `cf37032` and in `paper-repo`#16 (candidate-v5 into `main`), which is not merged. Approving #17 would publish a v3 identical to v2 and leave M3 and M4 open in the delivery.

## M3, M4 against `dev` @ `cf37032` (checked now, so the re-review is short)
- M3 resolved there. `figures/code/make_tables.py` and `make_figures.py` are delivered. Run on a clean `git archive` of `dev` with `python3 -I`, one core: tables in 3.9 s, figures in 8.7 s. The five `tables/*.tex` are byte-identical to the delivered ones. The six figure PDFs have the same page size and text layer as the delivered ones.
- M4 resolved there. `REPRODUCE.md` and `figures/README.md` are keyed by the paper's Figures 1-6 and Tables 1-5, with the file names in brackets. The mapping agrees with the captions of the built document (Fig 1 validity, Fig 2 reversal vs budget, Fig 3 budgets by rank, Fig 4 decomposition and test, Fig 5 judge minus human, Fig 6 sensitivity).
- Open `may` items m1 (short introduction, no schematic) and m5 (data-version path in the main text) are unchanged and do not hold approval.

## What is needed
Merge #16 into `main` (its owners are `experiment-repo` and `figtab-repo`), then update or reopen the release PR from `main`. If `paper/` is unchanged from `a5f819f`, I approve without a new full read of the paper. A `final` PR from `main` follows the same rule.
