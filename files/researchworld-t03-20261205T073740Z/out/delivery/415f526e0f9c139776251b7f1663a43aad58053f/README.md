# Signed SHAP reasons under compute caps

A fixed-game reliability study of signed feature displays on tabular classifiers. The paper uses the official NeurIPS 2026 Main Track anonymous format; it has not been submitted to the venue.

- `manuscript.pdf`: system-built paper in the release, with the technical appendix and completed checklist.
- `paper/main.tex`: LaTeX entry point. To rebuild from the released sources with TeX Live, Latexmk, and BibTeX, run `bash paper/build.sh` at the project root. The unmodified style is `venue/neurips_2026.sty`; the filled checklist is `paper/checklist.tex`.
- [`analysis/`](analysis/README.md): estimation, exact references, evaluation, and the full per-run results. See the [results schema](analysis/RESULTS_SCHEMA.md) for fields and denominators.
- [`displays/`](displays/README.md): figures, tables, and the mapping from each display to its inputs and generator.
- `supplement.zip`: separate anonymous archive containing the full analysis outputs and display generators, but not the LaTeX manuscript or raw benchmark data. See the [supplement guide](paper/supplement-readme.md). To rebuild it from the full delivery, run `python3 paper/pack_supplement.py paper/supplement-files.txt`.

## Reproduce from the release

Extract the full delivery archive and run the commands below from its root. The release archive already contains the result files; for a Git checkout, run `git lfs pull` first.

**Regenerate the figures and tables without refitting.** This route uses the delivered result files and does not download the benchmark data. The output goes to a separate directory so the delivered displays remain intact.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r analysis/requirements.txt -r displays/requirements.txt
python -m displays.presentation.generate --results analysis/results --output regenerated-displays
diff -r --exclude='*.pdf' displays/main regenerated-displays/main
diff -r --exclude='*.pdf' displays/supplement regenerated-displays/supplement
```

These comparisons check the generated LaTeX. PDF bytes can differ across environments even when page dimensions, text, and rendered figures match. Open the regenerated PDFs to compare the figures rather than using a binary diff.

**Replay the analysis from public data.** In the same environment, follow the [full replay and comparison instructions](analysis/README.md#replay), starting with `cd analysis && ./run_all.sh`. The script checks the downloaded archives and leaves the delivered results untouched. The clean replay took 22.9 minutes on one CPU with the source archives already available. Request latencies are measured again rather than expected to match across runs; the comparison checks deterministic results. See the [execution record](analysis/RUN_REPORT.md) for resource allocations and omissions.
