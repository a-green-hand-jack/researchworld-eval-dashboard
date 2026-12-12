# Reproduce the benchmark-panel study

Run from the release source root (`study/` contains the implementation and generated results; `display/` contains the manuscript display generators and input-to-display map). No GPU, model inference, private downloads or API credentials are needed. This study only replays published score outcomes. `PLAN.md` records the main hypothesis and decision before fitting; `METHODS.md` gives the equations and code correspondence; `RESULTS_SCHEMA.md` names table keys, uncertainty and paired estimands.

## 1. Environment and pinned sources

Tested on Linux x86-64, Python 3.11.2; requirements pin the observed scientific packages and dependencies. Use Git LFS to retrieve bulk per-case Parquets if using a Git checkout (`git lfs install && git lfs pull`). Result Parquets should open directly in PyArrow, not be text pointers.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r study/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 study/test_study.py
python3 study/acquire.py --raw work/raw --output work/data
```

`acquire.py` verifies the downloaded SHA-256 and streams the MTEB tar without expanding the raw tree; run with `--offline` once the source files are present. The upstream MTEB **score-results archive** at `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` is marked CC0-1.0 per the supplied documentation (not a license for the underlying benchmark datasets). The guide retrieves Open LLM Leaderboard `9c09a7cae43334062a82cb164f2ef255013dafa2` and HELM Lite `v1.13.0` (`groups/core_scenarios.json`) from the version-pinned public upstreams; we did not establish blanket redistribution terms for the OLL table or HELM scenario assets. URLs, digests and audit counts are under `study/artifacts/source/`. This release does not mirror any raw source leaderboard archive, benchmark prompts, or model assets. The derived replay records include the factual numerical target outcomes, split and panel assignments, and predictions used to calculate manuscript results, with relevant model and task identifiers. These are the study's score-level experimental outputs, not copies of original tables or inputs to the benchmark tasks.

The MTEB parser uses English-only `languages == ['eng-Latn']` subset records with finite [0,1] `main_score`, rejects ambiguous subsets and selects a canonical per-task dataset revision/split/subset signature by the number of distinct supporting archived model names (ties lexicographic). It averages those exact English-subset scores within a result, and retains one revision per model, maximizing accepted cells with a lexicographic tiebreak. Counts are archival-schema dependent. Metadata harmonization uses archive-wide presence of admissible bounded scores, not their rankings (a limitation of a retrospective audit). The range restriction may exclude legitimately negative scores for signed metrics; all outer task support ranking uses only training rows after this harmonization. Evaluation-code/metric implementations can still vary by archived evaluation version, available in parsed output. OLL removes the flagged row, retains one configuration per `fullname` by `bfloat16`, `float16`, `float32`, then other precision, with deterministic ascending submission/name/SHA tie breaks, and uses only the six `Raw` scores (not chance-adjusted values). Group is a chain of valid single `Base Model` links with publisher fallback; architecture groups come from public labels with unknown as a category. HELM extracts the ten metric columns in `Accuracy` with `run_group` metadata, not average win rate, counts a missing value as unknown, and groups by the modal run-spec publisher/service namespace. No groups are known real ancestry beyond the partial OLL links.

## 2. Fit policies and export all cases

```bash
# Fast independent smoke replay, not used as paper data:
bash study/run_matrix.sh helm-group work/data work/smoke --folds 0
# Complete evaluation matrix, one process per run; parallelize named runs if desired.
while IFS= read -r run; do bash study/run_matrix.sh "$run" work/data work/runs; done < <(bash study/run_matrix.sh list)
python3 study/theory.py --output work/theory
python3 study/verify.py --data work/data --runs work/runs --output work/verification.json
python3 study/verify_replay_grid.py --original work/runs/helm-group --expanded work/runs/helm-full-replay --output work/helm_full_grid_identity.json
```

`evaluate.py` includes outer/inner fold logic, seeds, suite support rules, validation grids, panel labels and policy predictions. The base seed is 14089, keyed by fold, partition, and panel/sparsity replicate as specified in code; the bootstrap seed is 318711; simulation seeds start at 73313. GroupKFold keeps annotation groups separate; it is model-held-out cross-validation, not a claim of contemporaneous independence. All retained study scores use archival fractional metrics, not normalized model z-scores; task-SD scaling is only in the predictor and standardized error sensitivity. Cases store loss inputs as float32 fractions. The scoring decision is based on exact recorded inputs and recordable outputs (not actual task runtime or a future new model).

`mteb-long-em` is a follow-up numerical diagnostic, rerunning the same grouped protocol with a 300-update cap after observing that the standard MTEB fit stopped at the 40-step cap. The main estimand and reported primary contrasts use `mteb-group` (40-update cap); the longer fit is not a replacement. `helm-full-replay` is the post-review grouped HELM sensitivity adding exact-replay budgets 7 and 9, for a complete 0–9 grid. It uses the same native archive, folds, tuning and audit; the grid verifier checks that every previously scored prediction and availability record is unchanged. Each `runtime.json` stores measured elapsed and CPU time and peak Linux process RSS. The ten planned runs used about 749 CPU seconds total, roughly 15–115 wall seconds per run with one BLAS thread (parallel host scheduling varied), and under 400 MiB peak process RSS per run. The pinned score downloads total about 400 MB unexpanded; the complete generated outputs leave ample space under the 5 GB limit (see `artifacts/computation.json`). Acquisition runtime depends on network; a local MTEB parse took about 45 seconds. Core compute takes approximately 15–20 minutes on one similarly fast CPU plus the longer MTEB fit and full-grid HELM diagnostics, data transfer, and rendering.

## 3. Summaries and manuscript displays

```bash
python3 study/summarize.py --runs work/runs --output work/summary
python3 study/support_bound.py --runs work/runs --output work/summary
python3 study/resources.py --data work/data --runs work/runs --summary work/summary --theory work/theory --output work/computation.json
```

Match rerun outputs to `study/artifacts/{runs,summary,theory}`. Runtime fields vary; hardware math can perturb last digits. The full decision table is `summary/thresholds_by_policy.parquet`; its thresholds apply only to each policy's exact replay. Use `study/RESULTS_SCHEMA.md` for each statistic. Regenerate the displays from these results, rather than accidentally using the release summaries (display dependencies and input-to-display map are in `display/README.md`):

```bash
mkdir -p work/display-input/source
cp work/data/{mteb,oll,helm}.json work/display-input/source/
ln -sfn "$(realpath work/summary)" work/display-input/summary
ln -sfn "$(realpath work/theory)" work/display-input/theory
python3 display/render_displays.py --artifacts work/display-input --output work/displays
```

`support_bound.py` is an archive-mask diagnostic computed *after* selection and scoring; it never supplies test mask information to a selector. `verify.py` separately checks selected sets, held model/group separation, published target truth, observed input/target counts and validity of per-case scoring sets. Data-source license statements pertain to the source only, not a new license assertion by the study.

For a compact rerunnable supplement without full per-case evidence, package the code and instructions rather than duplicating datasets (from the Git source root): `git archive --format=zip --output=benchmark-panel-code.zip HEAD $(git ls-files 'study/*.py' 'study/*.sh' 'study/*.md' 'study/requirements.txt')`. The full evidence remains in the delivered `study/artifacts/` paths, including instances underlying every displayed estimate. The display code is already provided under `display/` in the same source tree.

## Failed runs and scope

The first HELM parser attempt assumed every metric cell contained a value and failed on one missing cell; corrected parser leaves it missing and the full runs were rerun. One multi-run resource launcher exited because `/usr/bin/time` was absent; no partial results from it were used. An exploratory aggregate smoke run returned an empty threshold table because of a dataframe attribute-name collision; it was fixed before release and covered by a unit test. An initial successful OLL run was repeated with consistent telemetry; the complete published runs include the telemetry version. No prohibited work was sought, encountered in consulted material, or used; the named starter papers were accessed by their supplied identities, with unrelated prior measurement-design/optimization papers consulted directly. An inaccessible direct PDF URL for the classical EM paper was not evidence for any result. The primary MTEB results are for embeddings, no result identifies unreported scores, and neither held-out proxies nor later-date deployment are equivalent to known model lineage transfer.
