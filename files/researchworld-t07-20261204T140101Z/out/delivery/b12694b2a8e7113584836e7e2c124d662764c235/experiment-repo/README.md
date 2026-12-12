# Reproduce the sparse benchmark evaluation study

The estimand is the uniform column mean of each frozen archived binary row, not a live leaderboard score. The primary comparison uses seven Open LLM matrices and held-out publisher namespaces; the six HELM matrices do not have a verified row-to-model-ID mapping. See `LOCK.md` for the pre-outcome design and adaptation notes, `OUTPUTS.md` for the case/summary format, and `RUNLOG.md` for actual runs and limitations. The final delivery directory is `reproduction/` in the paper's source repository.

## Environment and data

From `reproduction/` (or the analysis repository root), use Linux x86-64 with CPython 3.11.2 and the pinned packages in `requirements.txt`. Neither inference APIs nor a GPU are used. `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt`. CPU Python and BLAS numerical differences can affect learned seeds' last-bit results; the delivered exact cases are the reference for regenerating publication numbers.

```sh
python3 dataio.py --fetch         # fetch pinned raw data, verify SHA-256 before joblib load, build work/design/
python3 selftest.py              # synthetic invariance, exact probability math, rank and bootstrap tests
```

The only source data are the `.jbl` files and two model lists named by the task, fetched from the public packaged score snapshot of Zhang, Dorner and Hardt at `55faff496947789f94e6b5908c77cbc3e84f81ad`. Exact download paths and expected hashes are in `data.sha256`; `dataio.py` fetches only these paths using TLS. The supplied task identifies the packaging as MIT; the records derive from Open LLM Leaderboard v2 (Fourrier et al., 2024) and HELM (Liang et al., TMLR 2023). Package attribution does not make the delivered work a new license grant or assert that this study redistributes the raw matrices. No accompanying research code, pages, or methods from the data-distribution project were used. Joblib data are verified against the pinned hashes before deserialization; do not deserialize arbitrary third-party substitutes. `design/model_folds.csv` preserves row indices and names without trusting the HELM global list to map onto specific rows.

## Rerun fits and queries, or regenerate from delivered predictions

Fit runs are independent by panel and use one numerical thread per process. For example, on an ordinary CPU workstation, select `--jobs` to match available CPU/RAM (the measured run setup and times are in `RUNLOG.md`):

```sh
python3 batch.py publisher --jobs 4
python3 batch.py name_random --jobs 4
python3 batch.py row_random --jobs 4
python3 batch.py lineage sibling_absent sibling_present --jobs 4
python3 summarize.py
python3 verify_cases.py
```

`batch.py` uses the verified local data and design files; do not skip the fetch/verify step. It records a log per panel, fails the batch if any panel fails, and `--resume` skips completed panels after interruptions. When changing settings, use a fresh `--out`. To run one fold directly, use `python3 run.py --regime publisher --benchmark arc_challenge --fold 0`. `dataio.rng` uses seed `36171102` and SHA-256 domain-separated streams; fold maps, optimizer initialization, K-means starts, source bias replay, query draws, and linked weighting draws are key-derived. Every primary panel carries 256 independent randomized draw indices; the first 32 met the locked Monte Carlo precision rule. The excess indices are kept but are not scored for publication.

To regenerate numbers just from the **delivered** cases, run these commands from `reproduction/` after `dataio.py --fetch` (needed for independent data checks and coverage). If your checkout contains Git LFS pointers instead of NPZ/JSON objects, fetch the tracked objects with `git lfs pull` first; the manifest will reject unresolved pointers.

```sh
sha256sum -c artifact_manifest.sha256
python3 summarize.py --cases cases --design design/inventory.json --out work/regenerated
python3 verify_cases.py --cases cases --design design/inventory.json
```

Numeric outputs are in `summary/`; gzip container timestamps may differ on rerun. `python3 panel_mechanism.py --out work/regenerated/mechanism_panels.csv` regenerates the fold-level same-core supplement (run `summarize.py` first to create `work/regenerated/` or use the script's default output). `python3 gp_variance_sensitivity.py` regenerates the separately labeled post-lock variance-axis check under `work/gp-variance/` from the delivered cases and pinned raw data. It changes only the source variance used to reblend existing gp-IRT predictions, not the primary, acquired answers, or ability fits. Recall that fit/runtime metadata and precomputed query predictions are case artifacts, not new measurements generated when summarizing. The figure/table adapter under `../figures/` consumes these CSVs and JSON; run `python3 figures/generate.py` from the paper root and follow its README for layout and direct display-to-result mappings. The PDF is built by the paper repository's document workflow, not by these commands.

Post-lock optimization diagnostic (not primary data):

```sh
python3 batch.py publisher --benchmark mmlu_pro --budget 32 --irt-steps 480 --primary-draws 32 --out work/solver480 --jobs 4
python3 cap_sensitivity.py --locked cases --alternative work/solver480 --design design/inventory.json
# Or score the provided alternative instead of refitting:
python3 cap_sensitivity.py --locked cases --alternative sensitivity/solver480 --design design/inventory.json
```

Its measured results are in `sensitivity/iteration_cap.json`. All reported primary values use the original locked fits.
