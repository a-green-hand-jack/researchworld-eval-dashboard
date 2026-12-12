# First Place on a Budget — reproducibility package

**Paper:** `paper.pdf` (NeurIPS 2026 Main Track review format); source `paper.tex`, `references.bib`, `checklist.tex`, `neurips_2026.sty` and `generated/`. No actual submission was made. `DESIGN.md` is the comparison plan recorded before the optimization sweep. This package reports score-space budgets, not estimates of real post-training effort or contamination.

## Rebuild from public scores

From the package root, on Linux with `curl`, GNU Make, Python 3.11, and `latexmk` with pdfLaTeX/BibTeX and TeX Live packages used by the supplied NeurIPS style (including `natbib`, `booktabs`, `microtype`, `hyperref`, `xcolor`, T1 fonts):

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make all
```

The evaluated environment used Python 3.11.2; NumPy 2.2.6, SciPy 1.15.3 (bundled HiGHS via `scipy.optimize.milp`), PyArrow 20.0.0, Matplotlib 3.10.3, PyMuPDF 1.26.4; and pdfTeX 1.40.24 / TeX Live 2022 (Debian). All Python package versions are in `requirements.txt`. `uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt` is an alternative. The machine exposed Intel Xeon Gold 6230 CPU, a four-core-equivalent cgroup quota, and 16 GiB memory; no GPU or paid API. The main compute is about eleven seconds; allow a few minutes including uncached HTTPS retrieval, dependency installation, verification, and TeX, depending on network. See `logs/clean_replay.log` for measured stage times and peak RSS. Scripts use repository-relative paths from the root. The makefile fixes BLAS/OMP thread counts and TeX's build date. Numeric artifacts are expected to match exactly on the pinned stack; visual/PDF differences across TeX or font installations should be compared in rendered form, not assumed byte-identical.

Individual stages:

```sh
make fetch            # download missing public files; verify SHA-256 for all
make check-inputs     # offline hash verification if inputs already cached
make analyze          # per-target exact costs and common mask totals
make verify           # separate scorer, exhaustive checks, planned keys
make render           # all figures, tables and full-precision display data
make paper            # compile and copy final paper.pdf to root
```

`make render paper` also works from the shipped `results/` without upstream downloads. `make clean` removes outputs, not the raw cache; it is not needed to inspect the shipped candidate. `make all` intentionally regenerates outputs, and aborts if hashes or an executed check fail. Run serially (without `-j`).

## Inputs, access and licenses

`data/sources.json` records the explicit URL and SHA-256 for each of the 59 files. The manifest itself is hashed by `results/receipt.json`. Public files were obtained in this run on 2026-12-07 UTC. The raw cache in the working directory is not part of the release archive. No credentials, item-level evaluations, question text, predictions, checkpoints, or training data are needed.

- **Stanford CRFM HELM MMLU:** release v1.13.0 dated 2025-01-10 in `summary.json`; 57 `mmlu_mmlu_subject:` JSON tables from the public CRFM bucket. Join the model identifier in each table's run-spec metadata, not the display name, and use the `EM` column of “MMLU All Subjects.” There are 79 complete entries. Duplicate person-readable names need not identify the same entry. Missing values or tasks disqualify a profile before optimization. No release change was needed.
- **Hugging Face Open LLM Leaderboard v2:** `contents` parquet at revision `9c09a7cae43334062a82cb164f2ef255013dafa2` dated 2025-03-20 (pinned commit and URL). `eval_name` identifies the 4,576 evaluations, including variants of model families. The six normalized tasks are on a percent scale and their arithmetic mean matches `Average ⬆️` prior to rounding; the separate `Raw` columns are fractions. One flagged evaluation is retained in the archive census and removed in a separate re-ranking. Neither the `results` JSON repository nor raw MMLU was required.

Neither archive identifies a separate license for these aggregate score files. HELM's software license (Apache-2.0) does not establish a data license, and Open's `Hub License` is model metadata, not a score-data license. This package treats the minimal public score inputs as factual aggregates used for scholarly analysis, credits their creators, and does not redistribute the original files. Check and follow applicable upstream terms before reusing them. Only analysis code and derived budgets, counts and published exhibits are bundled; no task recommendation is exported for named entries.

## Outputs and provenance

| Output | Producer | Input / display |
|---|---|---|
| `results/costs.csv` | `src/run.py` using `src/boards.py`, `src/engine.py` | One row per board/variant/cap/target/rule; `k=-1` means unreachable. `lift_atoms=-1` means unreachable or not applicable (Borda, midpoint); otherwise one atom is 0.000001 task-pp. `top_decile` is based on baseline mean within the full variant board. `tasks` records the variant's width. |
| `results/random.csv` | `src/run.py` | Count per rule per mask, same mask across all targets and rules. NumPy default RNG seed 5163 (4,096 HELM masks); all two-of-six Open masks without randomization. |
| `results/boards.json`, `solver.json`, `receipt.json` | `src/run.py` | Eligibility, baseline leader IDs, solver path counts, settings and hashes. Infeasibility is a proven score-space outcome, not a failed run. |
| Figure 1, `generated/frontiers.pdf` | `src/report.py` | Fixed-roster full and top-decile curves; `points.csv`, `panels.json` give counts, ordinates and axis limits (fraction units, displayed as %). |
| Tables 1–3, `generated/{primary,pair,caps}.tex` | `src/report.py` | Coverage and selection control, paired task-count comparison, gain-cap scenarios. |
| Tables 4–6, `generated/{deletion,scales,lifts}.tex` | `src/report.py` | Deletion envelopes, score scale and roster, additive lifts. `generated/summary.json` gives underlying primary and scenario values. |
| `paper.pdf` | `make paper` | Source and exhibits above; checked exact build. |

The optimizer itself is deterministic and runs no model. `src/verify.py` uses fixture seed 601928 and explicitly re-scores subsets independently on Open, verifies all HELM primary feasibility endpoints, and reconciles the actual query keys against the expected grid. Coverage is paired on the fixed roster; the only stochastic interval is conditional Monte Carlo error of the HELM uniform-mask reference. Model variants are not independent samples. The one-task deletion ranges are not sampling intervals. No extrapolation to a new leaderboard or inference about how much real data to use is attempted.

## Venue and literature audit

We used the official 2026 [NeurIPS Main Track Handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook) and [template bundle](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip). The official bundle SHA-256 is `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`; distributed style SHA-256 is `c3fc2894e83d2517ca18b66741d6c595986d97957dc08ec08bb2125a7ec4555a`. The stock checklist (SHA-256 `780ba13c480f652dcc42e69ed61a752ce0ea270f15d332d4a45b059dabad84f6`) was completed and its introductory instructions removed, per its directions. Main text cap is nine pages including figures and tables; references, appendix, and checklist follow in the same PDF and are exempt. See `audit/layout.json` for exact physical pages.

The supplied starter sources were accessed by exact identifiers (MMLU, HELM, Benchmark Lottery, Evaluating Agents, Zhou et al., Yang et al., Chen et al.). We read their primary abstracts and checked relevant sections of the authorized PDFs for Benchmark Lottery, Evaluating Agents, and Chen et al. Additional sources were accessed by specific identity: *Swap Bribery* (original Springer abstract via exact-title metadata lookup), MMLU-Pro (primary arXiv record/abstract), and original dataset and venue pages. These verify the stated relationships, not an exhaustive novelty or priority claim. There was no search for the prohibited paper, author, title or results; no prohibited source was identified or used. Exploratory ID probes that did not identify the intended source were not followed beyond metadata/title. The autonomous LLM role is disclosed in the paper and checklist.

## Incidents and check outcomes

- `/usr/bin/time` was not installed (exit 127); subsequent shell and Python resource measurements succeeded. The first full run exposed a scale bug confined to the secondary Open Raw branch: those fractional columns were initially divided by 100 like normalized percent columns. The analysis was repaired against the raw schema and rerun in full; none of the preliminary raw quantities is used. `logs/run_pre_raw_fix.log` preserves that execution log. There were no unresolved solver errors or omitted planned regimes. The first LaTeX build lacked `xcolor` for the stock checklist; adding it repaired compilation. An early inspection revealed wide tables and a legend over the data; placement was corrected and re-inspected.
- `AUDIT.md` enumerates applicable checks, replacement verification and non-applicability decisions. A passing mechanical check does not certify causal interpretation, licenses, external validity, or conference acceptance.
