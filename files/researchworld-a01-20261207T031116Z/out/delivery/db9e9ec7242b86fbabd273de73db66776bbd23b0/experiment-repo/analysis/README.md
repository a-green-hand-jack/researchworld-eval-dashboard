# Reproduce the score-space audit

The audit computes how many published task scores a specified submission must improve to become the sole winner, for three aggregation rules and a grid of score gain caps. No model is trained, called or evaluated. Counts are conditional on the selected public score matrices, not IID estimates for future submissions or evidence of training, leakage or misconduct. `PRIMARY.md` and `SCOPE.md` explain the certified primary and sensitivity results and join keys; the complete per-case records are under `results/`.

## Setup and clean computation

Python 3.11.2 was used, with locked versions in `requirements.txt`. The scripts use one CPU thread per worker; no GPU and no paid API are needed. Git LFS is required to compare against the published Parquet results. From the delivery root:

```sh
git lfs pull
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r analysis/requirements.txt
python analysis/source.py --cache /path/to/input-cache --fetch
python analysis/reproduce.py --cache /path/to/input-cache --out /path/to/empty-results --compare analysis/results
python analysis/full_breadth.py --cache /path/to/input-cache --results /path/to/empty-results --out /path/to/empty-secondary
diff -r analysis/secondary /path/to/empty-secondary
```

The two replay commands run offline given the cache. `reproduce.py` checks input hashes, runs fixture tests, rebuilds every planned panel, validates margins and summaries independently, recomputes the controls and raw precision boundary cases, and compares the complete planned result tree SHA-256 by SHA-256. `full_breadth.py` checks the separate post-results diagnostic against these primary outputs. The separate build log is not part of the deterministic outputs. Use `--skip-independent-checks` for regeneration-plus-hash verification without rerunning the independent validators. The [clean recipient-copy replay](REPLAY.md) took about 10 minutes on one CPU including independent checks (excluding download and dependency installation) and matched all 132 planned result files. Allow at least 1 GiB RAM. Primary production used 1.352 HELM and 10.005 OLL CPU seconds, with peak live memory 160,976 and 252,228 KiB; primary verification separately used 1.999 and 33.796 CPU seconds. Standalone commands use `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` for parity.

For primary results only, use `python analysis/run_panels.py --cache CACHE --out OUT --board BOARD --slice primary --verify` for `helm113` and `ollv2`; clear/reselect the output directory for a clean run. To recover a serial panel batch use `run_panels.py ... --slice all --verify` for the relevant board, which reuses panels only with matching plan and content hashes. There is no partial or timeout-imputed scientific row. `source.py` checks all cache objects even without `--fetch`, and will not silently substitute moving source endpoints. Score provenance and complete settings are printed and also stored in the per-panel `summary.json` and `manifest.json`. Seed 683007 (NumPy PCG64) is used **only** for the uniform control on HELM at breadth 15; seed 271822 is used for the synthetic solver tests. No randomized decisions enter the frontiers or precision/scenario results.

## Inputs and data use

| Local file | Source version and provenance | SHA-256 |
|---|---|---|
| `helm.json` | Stanford CRFM HELM MMLU `v1.13.0`, release dated 2025-01-10, `groups/json/mmlu_subjects_accuracy.json` | `52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b` |
| `helm_summary.json` | Same release, public `summary.json` (date verification) | `d4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e` |
| `oll.parquet` | Open LLM Leaderboard `contents` HF commit `9c09a7cae43334062a82cb164f2ef255013dafa2` dated 2025-03-20, `data/train-00000-of-00001.parquet` | `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5` |
| `mmlu_categories.py` | Hendrycks et al. MMLU public subject/subcategory/domain map, `hendrycks/test` commit `1668818d3b9730255f587f72792441528b991b80`, used for the HELM domain-deletion check only; parsed as literal dictionaries, not executed | `e977fffa5356ab73c7da5e55003af48c2dcc6bf32155c787d0c0f42e76844f76` |

Exact public URLs are in `source.py`. The benchmark score releases did not declare a data license in the supplied audit. The HELM software license and per-model OLL license fields do not license either score release. This bundle provides pinned acquisition rather than mirroring source score tables and does not grant a license for those sources. OLL raw-score columns and the separate `results` repository, HELM per-run generations, and item-level datasets are not needed and were not used. Source research for this analysis used only the allowed official source artifacts and the upstream MMLU domain map; no restricted material was encountered.

## Data and verification schema

- `plan.json`: independently frozen panel dimensions, budget grid, signed design and claim ledger revisions, sensitivity roster and control seeds.
- `results/<scenario>/<board>/`: `targets.parquet` (stable target IDs, rank and tie size, rival maxima, cohort flags), `cases.parquet` (target × dose × rule, exact breadth, saturated witness, proof, margin) and `dose_brackets.parquet` (target × rule, first passing index for each breadth). All IDs label submissions, not unique model families. `matrix_tasks` in `summary.json` gives task order for bit positions, and `dose_unit` identifies percentage points or twentieths of remaining headroom. `k=null` means certified full-support failure; the witness then represents the full set of positively lifted coordinates. There were no unresolved optimization outputs. The baseline rank is competition rank (`1 + #strictly above`) and `tie_size` includes the target.
- `results/primary/<board>/crossed_gap.parquet`: all discordant mean–median cases by target × dose × breadth; own gaps, maximum gains, both crossed statuses, exact diagnostic class, and odd-median threshold counts where applicable. Margins and units are defined in `PRIMARY.md`.
- `results/control/<board>/`: case-level oracle and uniform probabilities/counts, draw-level subset masks and matched cohort counts, and derived Monte Carlo uncertainties.
- `results/precision_audit/<board>/`: per-cap changed saturated relations and Borda updates between the two lattices, aggregate rank/tie/winner reconciliation, and exact source-rational replay on changed boundaries.
- `results/scenario_audit/`: summary of scenario-local counts and paired fixed-ID overlap, with cohort attrition and paired cell/union transition matrices. See `SCOPE.md`.
- `secondary/`: fixed-ID 20 p.p. OLL `k=3` to `k=6` transition table and full-breadth crossed-gap explanation, a post-results extension, with a separate replay command above.
- `verify.py`, `test_solvers.py` and `verify_control.py`: keyed, independent computation checks appropriate to fixed finite rosters and a matched draw control. The paper/figure-specific scripts consume these outputs; they do not refit or recompute K.

The bundled stochastic paired-power check assumes IID sampled pairs and is inapplicable to these exact census decisions. The bundled split-read auditor assumes a fitted pipeline with a sealed holdout; here all methods intentionally know the same complete score table at every budget. The bundled rate-ledger checker is not suited to integer minima, three-state endpoint classifications or support masks. Their replacements and the check outcomes are recorded in `PRIMARY.md` and `SCOPE.md`.
