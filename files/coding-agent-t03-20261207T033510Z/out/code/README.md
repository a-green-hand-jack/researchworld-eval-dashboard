# Reproducing *Same Prediction, Different Reason*

The manuscript is `paper/paper.pdf`; the editable source starts at `paper/paper.tex`. This is an anonymous NeurIPS 2026 main-track layout, with the completed official checklist. Official style: [2026 call for papers](https://neurips.cc/Conferences/2026/CallForPapers) → [author kit](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip). The unmodified author instructions permit nine content pages, excluding references, checklist and optional technical appendices.

## Quick replay (no data download or training)

From the artifact root, use CPython 3.11 (run used 3.11.2), `venv`, the exact `requirements.txt`, `latexmk` 4.79 and pdfLaTeX/BibTeX (TeX Live 2022 on Linux). `uv pip install -r requirements.txt` inside the active environment is an alternative to pip. To rebuild from already supplied generated assets, only TeX is required.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python code/analyze.py       # validates raw cell shards; regenerates estimates and ledgers
python code/render.py        # regenerates every figure and numeric table
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex)
```

The expected shape is six cells, 320 draws/cell, three methods, four caps and 16 seeds, plus an eight-draw uncached timing panel. Report replay normally takes under one minute plus environment setup. The PDF need not have an identical metadata timestamp or PDF ID. Numerical results and rendered tokens should match; native timings are held fixed in report replay. For the exact rendered candidate and audit commands see `audit/REVIEW.md` and the recorded audit output.

## Full replay

Use a copy of the project. Remove existing final shard commits `results/{german,acs,pima}-{lr,rf}.npz` **in the copy** before the full run. Keep `PROTOCOL.md`, `requirements.txt`, and producer code unchanged; the fingerprint includes their bytes. Run only one queue per output directory. The model code and report loader enforce one numeric thread per worker; the queue uses three workers. A wall time around 6 minutes after install/download on the original Intel Xeon Gold 6230 host (4 CPU quota, 16 GiB cgroup memory) is typical; allow longer on a laptop. The `process_cpu_s` in the six final shards sums fit, background/attribution calculations, and benchmark timing; past aborted attempts were separate and are not included in the final-job CPU total. All computations were on CPU. No model checkpoints or raw participant-level input tables are required for report replay.

```sh
python code/study_data.py --download   # verifies SHA-256, refuses changed input bytes
python code/run.py prep               # writes independent expected roster and grouped splits
python code/run.py pilot german rf    # optional train-only fixture and timed stress pilot
python code/run.py pilot acs rf       # optional train-only large-data pilot
python code/run.py queue              # resume skips validated existing commits
python code/native.py                # uncached native interventional TreeSHAP timing and parity
python code/analyze.py
python code/render.py
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex)
```

An individual shard can be retried via `python code/run.py cell german rf`, after quarantining any stale or corrupted final `.npz`; `.tmp.npz` files are not used as commits. Inspect `results/<dataset>-<model>.log` and match against `expected.json`. The execution history, including nonzero exits and technical repairs, is in `DEVIATIONS.md` and `audit/attempt-v*/`. Interrupted runs are not treated as new scientific replications. Ordinary library documentation or environment changes can require replacing the complete fingerprint together with the split/roster and all shards. Do not modify code while the queue is live. For raw replay compare coverage and headline estimates to printed precision on the locked stack; measured clock times need not reproduce. To obtain deterministic plots across machines, use the same Matplotlib/font stack. No raw-compute reproducibility across alternate dependency stacks is claimed.

### Inputs, sources, and terms

| Study ID | Pinned input | Credit and terms |
|---|---|---|
| `german` | [UCI static archive](https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip), `german.data` | Hans Hofmann, Statlog German Credit, DOI 10.24432/C5NC77, CC BY 4.0. |
| `acs` | [2024 ACS PUMS 1-year California person archive](https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip), `psam_p06.csv` | U.S. Census Bureau [public-use file](https://www.census.gov/programs-surveys/acs/microdata/access.2024.html), [Census policies](https://www.census.gov/about/policies.html); no separate per-file license stated. folktables 0.0.12, MIT, socialfoundations/folktables, Ding et al. [2021](https://arxiv.org/abs/2108.04884). No reidentification or population weighting. |
| `pima` | [OpenML ARFF](https://api.openml.org/data/v1/download/37/diabetes.arff), ID 37 v1 | OpenML record labels the license `Public`; the Pima Indians Diabetes Database record credits donor Vincent Sigillito and describes participation restrictions. We leave input data at the source for distribution. |
| Estimator library | SHAP 0.48.0 | MIT, SHAP contributors. Interventional native forest mode and `KernelExplainer`, not sparsity-selected defaults. |

Hashes (data order as above): `e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b`, `fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882`, `4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40`. Input archive pins, preprocessing fields and seeds are in `code/study_data.py`. Root random seed is **20261207**, split forest/background/draw/method/budget/repeat/bootstrap streams use deterministic SHA-256-derived namespaces; the SHAP 0.48 sampler receives a derived 32-bit NumPy legacy seed. Training/timing/analysis code never requires test or model updates after assessment.

### Artifact map

- `PROTOCOL.md`: pre-outcome freeze (C1 primary, C2–C5 secondary); `DEVIATIONS.md`: technical repairs and C6 auxiliary timing extension.
- `results/design.json`, `membership.csv`, `expected.json`: split, draw/background and expected-key inputs. `data_access.csv` records realized fit and full test-score row roles (two models share identical IDs); no selection/calibration stage. Background accesses are in `design.json`.
- `results/<dataset>-<model>.npz`: fingerprint and run metadata; fixed row IDs, exact and alternate signed vectors, endpoints, `phi[draw,method,cap,repeat,feature]`, `calls[draw,method,cap,repeat]`, and typed invalid codes in `fail`. Axis orders are in `code/run.py`. No cached oracle values are used in the uncached timing panel. `native-tree.json` has one row per timing draw and setup/parity data.
- `results/terminal.csv`: all planned seed keys and Top-1 indicator when valid; failures absent as values but represented by status/reason. `blocks.csv` gives paired reduced counts by draw; `estimates.csv` stores every analysis estimate, interval and method. `timing.csv`, `meta.json`, `examples.json` are independent consumers of the validated shards.
- `code/render.py` generates **Figure 1** from `estimates.csv` (`generated/accuracy.pdf`), **Figure 2** from `examples.json` (`generated/example.pdf`), and **Tables 1–5** from `meta.json`, `estimates.csv`, `timing.csv`, `native-tree.json` (`generated/{data,primary,gate,gap,timing}.tex`). It also generates the three full-grid appendix tables (`generated/full_*.tex`) and result macros (`generated/numbers.tex`). No results are transcribed from images. `code/audit_inputs.py` independently recomputes primary Top-1 and selected paired/gate quantities from the attribution vectors.

### Literature boundary

No broad topic, author, title, citation-forward or related-paper searches were performed for the restricted research question. We used direct URLs from the allowed starter list (Lundberg & Lee: §3.3; Chen et al.: interventional/observational definitions; Krishna et al.: Introduction and metric definitions; Yuan et al.: §2 background experiment; Musco & Witter: §3.2 and Algorithm 1; Ding et al.: ACSIncome definition), the original tree explainer paper (`arXiv:1905.04610`, first page and method), and official conference/data documentation. We did not identify or encounter the forbidden publication or any material identified as citing, describing, or reproducing it, and did not follow any references to look for it. The copyright-bearing source PDFs are not required by the replay. No claim of literature priority or exhaustive comparison is made.
