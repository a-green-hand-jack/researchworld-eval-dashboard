# Which Benchmarks Should We Run? — artifact and reproduction

- **Paper:** `paper/paper.pdf` (NeurIPS 2026 Main Track style; seven main-text pages, plus references, appendices and the official completed checklist).
- **LaTeX:** `paper/paper.tex`, `paper/checklist.tex`, `paper/references.bib`, `paper/neurips_2026.sty` and `paper/generated/`. The unmodified upstream style and template/checklist source are retained in `paper/official/`. In the filled checklist, a scheme-less legacy address is printed but not linked; no question or guideline wording was replaced.
- **Evidence:** `results/main/summary/{means,contrasts}.csv`, `results/main/{folds,plans,COMPLETE}.json`. In the working directory, `results/main/cases.parquet` also stores the per-model losses, supports and fitted risks. It is regenerated in a full replay. `PROTOCOL.md` records the score-blind design freeze; `logs/` records the main run and verification.

## Setup and quick checks

Tested on x86_64 Linux, Python 3.11.2, TeX Live 2022 (pdfTeX 1.40.24, latexmk 4.79). Use bash, curl, `sha256sum`, `diff`, `latexmk`, `pdflatex`, BibTeX, and normal LaTeX base/recommended packages including `natbib`, `booktabs`, `amsmath`, `graphicx`, `microtype`, `lineno`, `hyperref`, and Times-compatible fonts. On Debian a typical installation is `python3-venv curl latexmk texlive-latex-base texlive-latex-recommended texlive-fonts-recommended`. The NeurIPS style does not need to be installed system-wide. `requirements.txt` pins the Python environment (numpy, scipy, pandas, pyarrow, matplotlib, PyMuPDF, and dependencies).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash reproduce.sh verify
# Rebuild only the pre-generated manuscript, without any data download:
(cd paper && latexmk -pdf -halt-on-error -interaction=nonstopmode paper.tex)
```

`verify` checks the distribution manifest, numeric fixtures, exact PDF page inventory and link actions. It does not refit or fetch data. Tests include zero vs missing, a known paired denominator, overlap support, group exclusion, a deterministic tie and a simulation of the analytic variance formula. Figures were inspected at placed size. `check_pdf.py` checks PDF text coverage and internal/URI actions, including the PDF's benign initial-page action; it does not browse the external links.

## Full reproduction

```sh
bash reproduce.sh full reproduced
```

Use a fresh output directory. The command downloads and hashes inputs into `data/raw/` if absent, writes a fresh processed dataset and full replay under `reproduced/`, compares numeric summaries (absolute/relative tolerance `1e-10`), checks folds and chosen panels, regenerates LaTeX tables and figures, and rebuilds the paper. The main comparison is content based: build time stamps can differ. The rebuild preserves the recorded resources of the original experiment, not the timing of the recheck. The source archive omits the raw Open LLM table and row-level predictions; the full replay recreates the two processed matrices and all cases. `PYTHON=/path/to/python` can be passed to `reproduce.sh` to reuse an identical environment. Individual commands (from the artifact root) are:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python code/acquire.py --out reproduced/data
.venv/bin/python code/replay.py --data reproduced/data --out reproduced/run
.venv/bin/python code/summarize.py --run reproduced/run --out reproduced/run/summary
.venv/bin/python code/verify_results.py --run reproduced/run --data reproduced/data
.venv/bin/python code/displays.py --run reproduced/run --out reproduced/generated
```

The replay seed is `359531`. Seed sequences derive independent streams from task count, fold and design for partitioning, sampling and historical thinning. The 2,000-draw cluster bootstrap uses `19407`. `--pilot` on the replay entrypoint performs a one-fold reduced path smoke test; the paper uses no pilot output. The exact small-suite oracle enumerates subsets of the fitted covariance; it does not inspect held-out labels.

### Sources and data processing

| Input | Version / retrieval | SHA-256 of exact original input bytes |
|---|---|---|
| MTEB results archive (embedding models) | [`6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`](https://github.com/embeddings-benchmark/results/tree/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383), from GitHub codeload | `84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f` |
| Open LLM Leaderboard (generative language models) | [`9c09a7cae43334062a82cb164f2ef255013dafa2`](https://huggingface.co/datasets/open-llm-leaderboard/contents/tree/9c09a7cae43334062a82cb164f2ef255013dafa2), `data/train-00000-of-00001.parquet` | `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5` |

Exact URLs and integrity checks are in `code/acquire.py`; neither input requires an account. Downloads are not unzipped to disk. If upstream re-compresses a pinned archive and the digest changes, the script stops rather than silently proceeding. Keep raw scores in `[0,1]` or `[-1,1]` as appropriate until reporting. MTEB `data/processed/mteb_catalog.csv` lists the task IDs, dataset revisions, HF subsets and support used to form the panels. Group splitting uses namespace proxies (MTEB) and reported base-link components (Open LLM); neither guarantees true family exclusion. Benchmarks and model rows are not joined across leaderboards. See the paper and `PROTOCOL.md` for the difference between the complement and the common audit and for score-mask eligibility.

MTEB credits the Embeddings Benchmark contributors; GitHub repository metadata reports CC0-1.0. The Open LLM authors/contributors are credited through the public dataset snapshot. The pinned Open LLM card does not state a dataset license; the `Hub License` field refers to model assets. We supply a fetch script and summary evidence rather than redistribute Open LLM's input or the processed Open LLM table in the archive. Source code for this study is provided under `LICENSE-CODE` (not the upstream template or data). The preserved upstream formatting ZIP is from [NeurIPS 2026](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`; the template sets the nine-page body limit. No new model weights, prompts, generated text or human-subject records are supplied.

## Outputs and display provenance

`code/panels.py` implements covariance, regression, greedy and exhaustive search. `code/replay.py` writes test cases with key `(regime, endpoint, method, k, model)`, fold, group, macro-over-design MAE, MSE, raw MSE, fitted MSE, mean target label count, mean revealed count and valid design count. Losses in case files are in raw units. `code/summarize.py` creates the scale-100 tables; `code/verify_results.py` independently reduces and checks both headline contrasts and recomputes one model's predictions from its raw scores using a separate complete-case implementation and linear solver. `plans.json` uses zero-based indices in its fold's `task_names` order.

| Paper display | File generated by `code/displays.py` | Inputs under `results/main/` |
|---|---|---|
| Table 1: cohorts | `cohorts.tex` | `folds.json`, `summary/means.csv` |
| Figure 1: primary curves | `curves.pdf` | `summary/means.csv` |
| Table 2: paired audit | `audit.tex` | `summary/means.csv`, `summary/contrasts.csv` |
| Table 3: complement budgets | `budget.tex` | `summary/means.csv` |
| Figure 2: stress and reveals | `stress.pdf` | `summary/{means,contrasts}.csv` |
| Table 4: thinning, split, guard | `sensitivity.tex` | `summary/contrasts.csv` |
| Table 5: squared-error check | `calibration.tex` | `summary/means.csv` |
| Table 6: exact subsets | `exhaustive.tex` | `plans.json`, `summary/contrasts.csv` |
| Numerical prose | `numbers.tex` | the summaries and `COMPLETE.json` |

The main result is a matched-target selection contrast, not what happens when two policies drop different targets. Thin vs. core audit cases keep the held-out models and targets fixed; Figure 2 compares within-regime selector effects, not an absolute cross-regime degradation. The archive is intended for evaluating the described cohorts, not as a predictive leaderboard. Do not present imputed scores as measured results or use them for critical decisions.

## Resources, deviations and independent-study boundary

The independent archive replay re-downloaded the two pinned inputs, matched the processed matrices byte-for-byte and matched the panel paths, per-model loss records and summaries (tolerance `1e-10`). The delivered PDF was rebuilt from the replayed display inputs; page text and 72 dpi rasters matched. See `logs/final_replay_check.log`.

Worker: Intel Xeon Gold 6230 host, one numerical thread for the runs, no GPU, model inference or API calls. `logs/data.log` records about 54 wall seconds for checksum verification and parsing with cached downloads. Network time is separate and depends on throughput (about 397 MB of pinned inputs). `logs/confirm.log` measures about 44 seconds for the five-regime replay, including case output, and 15 seconds for aggregation with full bootstrap; measured replay peak RSS was 379 MiB (whole process; no extrapolation to download/build). A typical cached full reproduction on this host takes about two to three minutes plus environment setup; allow longer if fetching. Raw inputs plus processed matrices and the result tree take under 0.5 GB; the installed venv used about 0.63 GiB. These statements exclude the optional duplicate tree used to verify replay. There is no scheduler allocation standing in for measured memory.

An initial acquisition attempt called a missing `/usr/bin/time`; it did not start parsing. A subsequent parse hit a case-sensitive/casefolded name collision in Open LLM and stopped before writing; the parser now deduplicates casefolded names in a metadata-only order. The coverage-only probe compared catalog sizes; 24 core tasks was chosen to retain more complete rows and namespace clusters. A short functional replay and summary preceded the frozen main run. HELM Lite was downloaded and its format inspected, but was not modeled or included in headline evidence; two distinct leaderboards already supplied the primary and cross-domain test. No temporal extrapolation, prospective measurements, priced-evaluation experiment or true missing-target recovery was completed. Build/display issues fixed before release included a Python string escaping error in macro generation and an inherited scheme-less hyperlink in the checklist. The released estimator and folds are the same as in the recorded main run.

Literature was consulted via the named starter arXiv identifiers and the known JMLR Gaussian sensor-design paper. The only web search query was for the NeurIPS 2026 template (service returned unavailable); the template was fetched via the official conference site. No content about the prohibited prior study was encountered or used. An LLM-based autonomous research agent designed, implemented, verified and wrote the study; the experimental algorithms use no LLM calls.
