# Paper and reproduction guide

The delivered `paper.pdf` is the anonymous NeurIPS 2026 main-track manuscript. The source entry point is [`manuscript.tex`](manuscript.tex); the completed checklist follows the technical appendix. The official style is in [`../venue/`](../venue/).

- [`../experiments/README.md`](../experiments/README.md) describes the pinned scores, CPU environment, replay commands and result files. Fetch the LFS objects before inspecting bulk results.
- [`../displays/README.md`](../displays/README.md) maps the figures and tables to their generators and input estimates.
- [`../sources/lineage/README.md`](../sources/lineage/README.md) documents the separate model-link mappings and their construction.

## Check a fresh release

Extract the delivery archive in a new directory and run these commands from its root, alongside `paper.pdf`. The archive already contains the bulk case files; Git LFS is only needed when using a Git checkout. Use Python 3.11.2 to match the recorded environment.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r paper/requirements.txt
python -m pip check
python experiments/test_experiment.py
python -m unittest discover -s displays/scripts
```

Check that the three full-roster policy tables regenerate from the released aggregates without downloading source scores or writing to the delivered displays:

```sh
check_dir=$(mktemp -d)
python displays/scripts/generate.py --operational-only mteb oll --display-root "$check_dir"
for table in mteb-operational-policy-paths oll-operational-policy-paths oll-operational-task-composition; do
    cmp "$check_dir/tables/$table.tex" "displays/tables/$table.tex" || exit 1
done
rm -r "$check_dir"
```

For the full score replay and audit, follow the experiment guide from `experiments/`. Recompute in a separate copy: restoring the pinned Open LLM Leaderboard source creates local files not distributed in the bundle. Follow the display guide from the release root to regenerate the remaining figures and tables. The lineage mapping guide documents its extra dependency if reconstructing the maps rather than using the delivered inputs.

## Rebuild the PDF

From the release root, run the build command in [`../.forgejo/document.json`](../.forgejo/document.json). It uses `latexmk`, `pdflatex` and BibTeX (TeX Live 2022 in the document build), and does not require network access or the historical source scores when the rendered displays are present.
