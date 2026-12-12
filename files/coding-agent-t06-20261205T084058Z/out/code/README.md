# Pairwise leaderboard stability — reproduction

**Paper:** `paper/main.pdf` (NeurIPS 2026 main-track format, six content pages, with technical appendices and filled checklist). Source entry point: `paper/main.tex`. This is a research deliverable, not a representation of submission or acceptance. Use and interpret this as a **static-data, fixed-design audit**; it does not operate on a live leaderboard or estimate actual corruption.

## Start from a fresh directory

Use Linux x86-64, Python 3.11 (tested 3.11.2), `curl`, and `latexmk` with pdfLaTeX and BibTeX. The tested LaTeX distribution is TeX Live 2022/Debian (pdfTeX 1.40.24, BibTeX 0.99d, latexmk 4.79; texlive-latex-base/recommended/extra, texlive-fonts-recommended and cm-super are sufficient). From the extracted directory:

```sh
sha256sum -c SHA256SUMS       # archive only; verify before regenerating outputs
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh reproduce.sh
```

`reproduce.sh` downloads the inputs if absent, checks SHA-256, runs unit tests and the full CPU experiment, generates exhibits, compares replayed outputs with `results/`, rebuilds the paper and inspects the PDF. It writes fresh experimental records to `replay/` and refreshes `paper/generated/` and `paper/main.pdf`. Counts, row keys and categorical results must match exactly; float differences are allowed only within an absolute or relative tolerance of `2e-10`. Runtime and PDF timestamps are not golden values. The compiled proof checker requires that all fonts be embedded and inspects the actions of all PDF links. To compile only the distributed LaTeX (no data or Python needed), run `cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex`.

Run time on one Xeon Gold 6230 thread was about **two minutes** for the final experiment and follow-up before rendering/building. Allow about three minutes of computation on a similar CPU; dependency installation and retrieval of ~204 MB depend on network speed. The larger final process peaked below 0.6 GiB resident memory; 2 GiB free RAM and 1.5 GiB free disk are a practical allowance for downloads, the venv and results (not measured peaks of the entire project). See `RUN_LOG.md` and `results/*resources.json` for measurement scope, the independently regenerated results, and the optional exhaustive Arena one-edit check. No GPU or paid API is needed. `DATA=/path/to/data sh reproduce.sh` reuses correctly named, checksum-matching inputs. `OUTPUT=other_name` overrides the replay directory. A reduced pipeline smoke run (not paper results) can be executed after acquisition:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python src/run.py --smoke --out scratch/smoke
.venv/bin/python src/box.py --out scratch/smoke
.venv/bin/python src/exhibits.py --results scratch/smoke --out scratch/generated --smoke
```

## Data sources and fingerprints

`src/acquire.py` uses these exact revisions, no account or API key, and rejects any existing file with a mismatching checksum rather than overwriting it. If a download is blocked, manually place the pinned bytes under `data/` (or `DATA`) and rerun. Raw files, releases of altered data, participant or row identifiers, and conversation text are not distributed. The sources below retain their original licenses; the code license does not extend to them. Dates are release/repository evidence, not assumed sampling dates.

| Source and credit | Immutable revision | Local file | License | SHA-256 |
|---|---|---|---|---|
| [LMSYS/LMArena 55k Kaggle-derived Arena snapshot](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/tree/18c298340948c0e7f7727399fd459cca6ce0ca6f); cite Chiang et al. | `18c298340948c0e7f7727399fd459cca6ce0ca6f` | `train.csv` | Apache-2.0 | `0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2` |
| [LMSYS MT-Bench human judgments](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/tree/f7d2896d2cc5d80f8b55c2bbc722613555233c25); cite Zheng et al. | `f7d2896d2cc5d80f8b55c2bbc722613555233c25` | `human-00000-of-00001-25f4910818759289.parquet` | CC BY 4.0 | `4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769` |
| Same MT-Bench release, GPT-4 pair judgments | `f7d2896d2cc5d80f8b55c2bbc722613555233c25` | `gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet` | CC BY 4.0 | `57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71` |
| [FiveThirtyEight historical NBA Elo data](https://github.com/fivethirtyeight/data/tree/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo), game information from Basketball-Reference | `4c1ff5e3aef1816ae04af63218015066e186c147` | `nbaallelo.csv` | CC BY 4.0 | `d46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc` |

The study uses all non-self Arena rows, the NBA regular season ending in 2015 (`lg_id=NBA`, `is_playoffs=0`, `_iscopy=0`, neutral venues excluded), and MT-Bench cells shared by both panels with identical canonical model-conversation records. The NBA schema check found 1,228 home rows and two neutral rows in that slice; the neutral rows were excluded so the home covariate has its advertised meaning. Raw row IDs only verify uniqueness in memory. In MT-Bench, literal conversations are used locally to verify matching; no textual characteristics enter the fit. Every supported cell contributes a single human rating selected uniformly among its human rows; previously collapsed GPT-4 order disagreement is a half-label. Ties enter all fits at weight one with response 0.5 and are uneditable. In the primary MT-Bench comparison only cells decisive in both panels are editable. This controls the fit and edit support, not judge instructions or self-preference.

**Seeds:** NumPy `default_rng` (PCG64). MT-Bench initial human row selection `51491` in sorted cells and published row order within each; uniform draws with `SeedSequence([490171, batch, index])` where batch is 0 Arena, 1 shared MT, 2 NBA, and index runs in grid order `0.001, 0.005, 0.01, 0.02, 0.05`; paired MT question bootstrap `720143`; alternative human rows `27182`. Witness selection is deterministic, with stable row order as the within-score tiebreaker. Exact nonlinear solve means convergence of the logistic score equation in double precision, not exact arithmetic. The experiments are finite-snapshot stress tests; there is no train/test split.

## Results and evidence map

CSV keys are described below; `dataset` is `arena`, `human`, `gpt`, `nba`, or a named sensitivity variant. `ridge` is the summed-loss penalty coefficient. `fraction` is the nominal budget divided by all fit rows, not by edit-eligible rows; `k` is the actual integer cap, with half-up rounding. `leader` and `adjacent` in the pair tables are boolean membership in the two contrast sets (the top-two contrast belongs to both). Margins and losses are in logits; positive `margin_*` retains order. A blank witness count means no verified witness found, never zero edits. `inf` remainder or `-inf` lower margin means no finite certificate for that row. `cert_max` is the largest scalar-certified count, so the minimum adverse budget is at least `cert_max+1`. `combined_cert_found` is a verified count, not an optimum. In `dose_summary.csv`, `union` is certified by either scalar or box (do not sum the two); witness is either rule. No sum treats different targets as independent samples.

| Display or claim | Generator and exact inputs |
|---|---|
| Table 1 (support), matching flow | `src/exhibits.py` selects `datasets.csv` at ridge 1 and the four primary datasets, computed by `src/run.py`; `data_flow.json` checks the MT cell and rating counts and duplicate/neutral filtering. |
| Figure 1 (uniform dose response), Table 2 (one-percent rates) | `src/exhibits.py` verifies/reduces `random_trials.csv` and `random_summary.csv`, with keys `(dataset, fraction, trial)` and `(dataset, fraction, endpoint)`; use all five budgets for the figure and exactly `fraction=0.01` for the table. Intervals are Clopper–Pearson for MC variability only; `strict` inversions have denominator all unordered entity pairs within that fit. |
| Table 3 (minimum edits and top gaps); abstract, threshold and NBA challenger claims | `src/exhibits.py` renders `box_endpoints.csv` at project endpoints and `datasets.csv` at ridge 1. Primary scalar refits and certificates are from `src/run.py` (`brackets.csv`); the follow-up certificate search is `src/box.py`. Critical NBA challenger is the minimum witnessed leader contrast from `brackets.csv` (`dataset=nba, ridge=1, leader=1`). |
| Table 4 (full vs diagonal, one percent); half-percent NBA certification | `src/exhibits.py` joins `audit.csv` and `box_audit.csv` within each `dataset,a,b,fraction`, ridge 1. It derives `dose_summary.csv` by endpoint and budget; select `nba,0.005,leader` for the half-percent statement. Exact paired loss delta is diagonal refit margin minus full refit margin. Counts use separate per-contrast searches. |
| Table 5 (alternate fits) | `src/exhibits.py` takes the minimum scalar certification count and smallest recorded witness over the corresponding endpoint in `brackets.csv`, with support from `datasets.csv`; excludes the four primary fits. |
| Table 6 (question bootstrap), matched-panel main-text diagnostics | `src/run.py` generates `question_bootstrap.csv` (paired question multiplicities), `human_panel_redraws.csv` (same questions, different human selection). `src/exhibits.py` generates bootstrap percentiles and count macros and re-reduces co-indexed draws into `mt_paired_random.csv`. Paired random-order comparison: `(fraction=0.01, endpoint=order)`, positive means more failures for the human fit. |

The LaTeX body uses automatic macros in `paper/generated/numbers.tex` for selected numeric callouts. `DESIGN.md` records the primary plan, and `FOLLOWUP.md` the separately labeled exploratory box check. The public replication does not require outside rankings, generated labels, private data, or access to the research-agent harness.

## Literature / template provenance and independence

The related-work review consulted only the authorized starter preprints via their direct arXiv identifiers (2403.04132v1, 2306.05685v1, 1703.04730v1, 2011.14999v1, 2501.17858v1, 2504.20879v1, 2508.11847v1) plus original dataset documentation. We checked the original Bradley–Terry bibliographic record but could not reliably retrieve the full 1952 article from the publisher/JSTOR endpoints; the paper instead cites the accessible formulation in Chiang et al. No search for, access to, or encounter with the excluded work or its commentary was observed. A search for the official venue formatting instructions returned no results from the search service; the template was fetched directly from the NeurIPS 2026 Call for Papers link. The [official template ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) has SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`; the bundled `neurips_2026.sty` is unchanged. The official checklist has been answered; the displayed bare directory URL in its guidelines is not emitted as a relative PDF link. LLM research assistance and its role are disclosed in the paper.
