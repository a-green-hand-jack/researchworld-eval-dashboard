# Presentation

[Exhibit contract](EXHIBITS.md): display keys, planned evidence, access trace, and proof gates. The contract is pre-result; it does not contain any estimates or candidate figures.

`render_forest.py` emits a vector PDF and a ledger/manifest pair from a keyed input bundle, without calculating scientific estimates. A later adapter must bind the bundle to the frozen analysis revision and full intended comparison grid. Nominal figure dimensions and font sizes use PDF points (1/72 inch); at placement the effective type is native size × placed width / native width. For horizontal forests, the panel checker's `y_min` and `y_max` fields hold the final numerical **x** limits, as recorded by `value_axis: x` in the manifest.

```sh
python3 -m unittest discover -s tests -v
python3 render_forest.py input-bundle.json build --stem tradeoff
python3 "$SKILL_DIR/scripts/check_panel_data.py" build/tradeoff-points.csv build/tradeoff-panels.json
```

`python3 render_table.py table-bundle.json build/main-workflows.tex` writes a booktabs tabular (without figure/table float or caption) and a `-cells.json` map bound to the exact source keys. It requires a complete keyed row/column grid, explicit units/statuses, and reasons for unavailable values; `tests/test_render_table.py` demonstrates the bundle schema. It never chooses a winner or computes a derived result.

`build_exhibits.py` is the study adapter for analysis's exported `metrics.csv`, `contrasts.csv` and `bias_variance.csv`. It checks direction, replay count, exact keys, both-arm paired-effect arithmetic for the main endpoints, additivity of matched effects, and the MSE decomposition. It writes source-key maps for every rendered point/cell and SHA-256 receipts for inputs and outputs. The analysis owner supplies the lock, unchanged result snapshot and its exact generating command. Run against only the frozen evaluated results:

```sh
python3 build_exhibits.py --results reproduce/results \
  --lock PATH_TO_FROZEN_CONFIRMATION_JSON --analysis-revision FROZEN_ANALYSIS_REVISION \
  --out EMPTY_STAGING_DIRECTORY
```

Current inserts: `main-workflows.tex` (levels), `main-primary-effects.tex` (paired 95% and 97.5% marginal intervals), `practical-tradeoff.pdf`, `matched-mechanism.pdf`, `matched-loss-components.tex` (level decomposition), and `publisher-{scores,rank}.tex`, `openllm-row-{scores,rank}.tex`, `helm-row-{scores,rank}.tex` (all task/budget primary comparators in each regime). The complete keyed metrics retain the other protected arms. No results have been rendered while the study jobs are running; fixture passes are not candidate audits.

After opening the exact system PDF, record `revision`, `sha256`, `page_count` and `regions` (each with `label`, physical `page`, `minimum_tex_pt` and top-left-origin `rect_bp`) and run `python3 audit_proof_type.py document.pdf built-from proof-regions.json`. The type check binds the proof hash and diagnoses undersized extractable spans; it cannot sign off line weights, captions, math glyph roles, or pages outside registered regions.

Tests use synthetic inputs to check the renderers only, including an interval that does not contain its estimate and structural no-support. No mechanism graph or candidate manuscript proof exists here to run the other skill checks against yet. The official proof comes from the system's `paper-repo` document branch and must be inspected at its exact `built-from` revision.
