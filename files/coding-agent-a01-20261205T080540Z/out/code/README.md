# How Much Improvement Buys First Place?

复现入口：安装下列依赖，激活 Python 环境后运行 `bash reproduce.sh`。该命令从公开地址下载校验过的分数表、重跑分析、重新生成所有图表并编译论文。无需账号或 GPU。论文为 `paper/paper.pdf`，LaTeX 入口为 `paper/paper.tex`。

## Environment and run

Tested on Debian 12 userspace / Linux x86-64, CPython **3.11.2**, `uv` **0.13.5**, curl **7.88.1**, pdfTeX **1.40.24** (TeX Live 2022/Debian), `latexmk` **4.79**, BibTeX **0.99d**. The Python pins (including indirect dependencies) are in `requirements.txt`. Debian packages for building the official style and math/figure packages: `latexmk texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended cm-super` (plus standard `curl`, `bash`, `coreutils`). Standard Python `venv` + `pip install -r requirements.txt` also suffices in place of uv. Run from the unpacked bundle:

```sh
uv venv .venv --python 3.11
uv pip install -r requirements.txt
source .venv/bin/activate
bash reproduce.sh
```

The script uses `code/acquire.py` (HTTPS and SHA-256), `code/test_solver.py`, `code/analyze.py`, `code/render.py`, `code/fill_checklist.py`, `latexmk`, and `code/verify.py`. It verifies the regenerated intermediate/results/exhibit bytes against `RESULTS.sha256`. Per-step replay measurements go to `replay_logs/`. `ARTIFACTS.sha256` identifies distributed source, template, and PDF bytes (`sha256sum -c ARTIFACTS.sha256` before rerunning). To rebuild just the manuscript with bundled exhibits and checklist:

```sh
(cd paper && SOURCE_DATE_EPOCH=1796457600 FORCE_SOURCE_DATE=1 \
    latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex)
```

`SOURCE_DATE_EPOCH` stabilizes TeX metadata; it is not a measured compute time. If a different TeX installation yields different PDF bytes, verify the content/links with `python code/verify.py --built --results`. Replay of results does not require model states, evaluation requests, or LLM calls. Offline analysis is possible once the three files have been fetched and checked. The original bootstrap did not require special credentials.

## Data sources and permissions

`data_sources.json` is the authority for local paths, explicit source URLs, release/publication dates, actual retrieval date (UTC), and SHA-256. There are only three source files (~3.4 MB total). `python code/acquire.py --check` validates existing bytes without network. If a checksum fails, the script refuses to use the file; move it aside and reacquire rather than silently using a different snapshot.

- **HELM MMLU**, Stanford CRFM: `v1.13.0`, release date **2025-01-10**. `summary.json` verifies the release; `groups/json/mmlu_subjects_accuracy.json` contains all 57 subject score columns so only one table is necessary. No per-run artifacts were needed in the experiment (one subject JSON was probed for schema exploration). The [HELM code repository](https://github.com/stanford-crfm/helm/blob/main/LICENSE) is Apache-2.0; that does not establish a license for the score data.
- **Open LLM Leaderboard `contents`**, Hugging Face: commit **`9c09a7cae43334062a82cb164f2ef255013dafa2`**, snapshot date **2025-03-20**. Only the pinned `contents` Parquet file is used, not `results` or a live leaderboard. There is no separate score-data license on the pinned dataset card; `Hub License` is a model metadata column, not a license for `contents`.

The study uses small public aggregate fact tables for research and reproduces them from the publishers; it does not assume public access is permission to relicense or rehost the tables. The archive does not bundle input score tables, benchmark items, weights, or prompts. `outputs/` contains derived outcomes and hashed evaluation IDs, not the input task scores or chosen task sets. No rights in upstream data or templates are asserted. The tables cannot establish whether any particular developer used benchmark-related training data.

## Study record and exhibits

The decisions in `DESIGN.md` were written after schema checks and before running outcome computations. Rule comparisons use the same targets; the counterfactual for each target is separate. No tuning/train/test split, cross-model inference or forecast. Important sensitivities are not averaged away: the Open LLM single-deletion range crosses zero, and the ordering reverses under wider breadth at fixed cap and under the fractional-headroom assumption. `EVIDENCE.md` states exact evidence keys for results and displays.

| Exhibit | Generation |
|---|---|
| Table 1: feasibility, inverse frontiers, uniform placement | `code/analyze.py` → `targets.csv`, `random.csv`; `code/render.py` → `operating.tex`, `headline.csv` |
| Figure 1: two budget profiles | `code/analyze.py` → `profiles.csv`; `code/render.py` → `frontiers.pdf` |
| Table 2: paired contrast and task deletion | `code/analyze.py` → `targets.csv`, `perturbations.csv`; `code/render.py` → `paired.tex`, `headline.csv` |
| Table 3: rosters and cutoffs | `code/analyze.py` → `metadata.json`; `code/render.py` → `rosters.tex` |
| Table 4: census and finite thresholds | `code/analyze.py` → `targets.csv`; `code/render.py` → `conditional.tex` |
| Table 5: controls | `code/analyze.py` → `ablations.csv`; `code/render.py` → `ablation.tex` |
| Table 6: Open LLM leave-one-out | `code/analyze.py` → `perturbations.csv`; `code/render.py` → `deletion.tex` |

Table fragments and numbers used in prose (`numbers.tex`) are under `paper/generated/`; CSVs are under `outputs/`. Columns are fractions on `[0,1]` unless otherwise indicated. `min_total_gain` is a sum of fraction units (so it may exceed 1); report it as summed pp after multiplying by 100. `inf` means the endpoint cannot be reached under the held constraint, never zero or missing. `cohort_order <= 20` selects the primary subset in `targets.csv`; the rest of the file is the common nonwinner census. The cutoff is specific to the rule; `clean_shortfall` includes the positive rank margin. `perturbations.csv` counts both new and already-achieved firsts after deletion and gives the already-achieved subset separately. Differences are always rule minus mean. `headroom_fraction` has different cap semantics, and `matched_shortfall` uses artificial cutoffs. Seeds (NumPy `default_rng` / PCG64): **20261027** for HELM uniform placement (4,096 draws), **20261028** for HELM task deletion (400 draws); solver tests use **3029**. Open LLM uses exhaustive subsets for uniform placement and the midpoint control; both boards use all single-task deletions.

## Resources, run history, and curation

CPU only (host Intel Xeon Gold 6230, BLAS/OMP thread limit 1); no GPU, model training, paid API, eval calls or examples. The initial full analysis took **1.72 s** wall (**1.74 CPU-s**, 103,868 KiB peak child RSS), the final render **1.11 s** (1.10 CPU-s), and the final in-place LaTeX build approximately **2 s**. The measured smoke analysis took **0.93 s**; unit tests **1.22 s**. Expect well under a minute after Python dependencies and input downloads on a comparable CPU, with at least 1 GiB available memory and 1 GiB available disk for an environment and outputs (excluding system TeX). Dependency installation and network latency vary. See `logs/` for stage timing, exit status, peak child RSS (Linux `getrusage`), and validation. These are CPU command subtotals, not an audit of all environment setup, downloading, visual QA, or agent inference time. The main measurements are not extrapolated from the smoke test.

The first timing command failed because GNU `/usr/bin/time` was absent; the supplied Python timing wrapper replaced it. An initial Matplotlib run built its local font cache; later render timings are warm. Two LaTeX drafts failed (row-fragment `\input` alignment and missing `xcolor` for checklist macros); fixed before delivery, logs retained. A completed intermediate proof was superseded after checking table widths, title wrapping, a figure legend and the inherited checklist's bare `paperswithcode.com/datasets` link (visible text retained, invalid file launch removed). There were no failed scored board runs or unreported training runs; no GPU experiments were proposed. The HF blog/HELM individual group metadata guesses that returned 404 and a failed web tool call were not data inputs. The clean replay notes distinguish input recollection from reducing saved evidence.

## Literature boundary and template

Sources used were the supplied starting literature (direct known IDs), narrowly scoped holdout/leaderboard reliability material (Blum & Hardt via the PMLR proceedings), and documentation for the given boards and venue. The Chen, Lanctot and Dehghani PDFs were consulted in addition to their landing pages; the other paper citations use their abstracts/official proceedings metadata. A guessed ID while looking for documentation was unrelated video foundation model work; its title was seen and it was not used. No prohibited paper or prohibited derivative was identified, sought, or consulted. An unavailable web search was not retried on the research question. No model data, external code repository related to the prohibited study, or unpublished findings were used.

Official [NeurIPS 2026 main-track call](https://neurips.cc/Conferences/2026/CallForPapers) links to the [template archive](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. The `.sty` is unmodified. `paper/vendor/checklist-original.tex` is the official source; `code/fill_checklist.py` removes the instruction block, adds answers and fixes the non-web link without changing visible wording. The main text ends on page 6, within the 9-page NeurIPS 2026 main-track content limit; references, appendices, and checklist are excluded per the official instructions. The PDF is in anonymous review format; its footer is template boilerplate, not a claim of conference submission or acceptance.
