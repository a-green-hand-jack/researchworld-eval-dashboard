# Regenerate the figures and tables

Run these commands from the root of the paper checkout, after `git lfs pull` has fetched the binary results and raw archives. The tested environment is **CPython 3.11.2 on Linux x86-64**. The presentation requirements extend the benchmark's installation with pinned Matplotlib and rendering dependencies. No TeX installation or research-agent tooling is needed to regenerate the vector PDFs, TeX table bodies or keyed inputs.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r presentation/requirements.txt
python -m pip check
```

## Exact CIFAR-10H provenance (recommended)

Use an existing successful raw replay, or do one now. The replay does not download or refit the benchmark; it decodes the delivered per-case archive. Use fresh paths outside the checkout:

```sh
scratch=$(mktemp -d)
bash reproduction/replay.sh raw "$scratch/decoded"
bash presentation/regenerate.sh "$scratch/exhibits" "$scratch/decoded/runs"
```

The last argument is the directory containing `confirm/`, **not** the replay's root or its `results/` directory. The driver uses the delivered `reproduction/results/` as the authoritative estimate ledger and passes `--shards "$scratch/decoded/runs"` for the CIFAR-10H table. That witness check reads all four fixed-slice NPZs, reconciles the shared image roster and calibration counts, and checks packed probe acceptances. It reproduces the delivered CIFAR input-sidecar digests as well as the numbers. The replay and render use the same virtual environment.

If you only want to regenerate the exhibits without replaying the archive, use `bash presentation/regenerate.sh "$scratch/exhibits-reduced"` with no second argument. It reconciles the CIFAR table against `real_images.parquet` and `cutoffs.parquet` instead; its table body is the same, but its source locators and hashes differ from the delivered raw-witness sidecar.

## Outputs and checks

`presentation/regenerate.sh` invokes the five main exhibit selectors and the appendix formatter, writing all three PDFs, all thirteen table bodies, and the associated mark and cell records under `figures/`, `tables/`, and `ledgers/` in a new or empty output root. It never overwrites the paper's exhibits. The driver and [EXHIBITS.md](EXHIBITS.md) give the per-exhibit CLI commands and result keys.

On the tested environment, compare the raw-witness outputs to those shipped with the paper:

```sh
for f in presentation/figures/*.pdf presentation/tables/*.tex presentation/ledgers/*-input.json; do
    cmp "$f" "$scratch/exhibits/${f#presentation/}" || exit 1
done
```

If PDF bytes differ on another platform, compare the figure's mark JSON, axes and visible glyphs before treating a PDF serialization difference as a result discrepancy. Table bodies and numeric sidecars should agree. The unrounded evidence and all source digests are retained in the keyed records. Small size intervals can have endpoints that round to the same printed value in Tables 3 and 8; use the unrounded sidecars for interval widths or decision thresholds.

Optional renderer/formatter fixture tests:

```sh
python -m pip install --only-binary=:all: -r presentation/requirements-test.txt
python -m unittest discover -s presentation/scripts -v
```

Fixtures are tests, not study evidence. The presentation team's additional audit helpers are optional and are not needed for regeneration or the fixture tests. With a local copy of those helpers, set `PRESENTATION_SKILLS=/path/to/skills` when invoking the driver to rerun the mark and cell audits; otherwise the Appendix audit record contains no checker runs. The delivered `presentation/ledgers/` includes the original numerical and structural audit records. See [CLEAN-ENVIRONMENT.md](CLEAN-ENVIRONMENT.md) for the independent clean-environment check.
