# Width and the Two Clocks of Delayed Generalization in Modular Addition

The release contains `paper.pdf` and its complete LaTeX source, formatted with the official NeurIPS 2026 style. It is a preprint, not a conference submission.

- `paper/main.tex`: manuscript entry point; `paper/checklist.tex`: completed paper checklist.
- `experiments/README.md`: pinned CPU environment, exact training and reanalysis commands, and the synthetic data recipe. Configurations, seeds, and per-case records are under `experiments/{configs,results}/`; `experiments/experiment_log.md` reports deviations and measured compute. There is no external dataset snapshot.
- `presentation/README.md`: commands and inputs for reproducing the figures and tables from the analysis outputs.
- `bibliography/README.md`: bibliography provenance; `venue/README.md`: official style provenance.

## Verify and reproduce

Extract the release tarball and run the commands below from its root. The tarball includes the case records and does not require Git or Git LFS. If using a repository checkout instead, run `git lfs pull` first.

```sh
sha256sum --check --quiet paper/release-data.sha256
```

This checks the shipped bulk result files against their recorded SHA-256 digests. It catches missing or damaged files and unresolved Git LFS pointers; it does not rerun the analyses.

To verify the numerical results without retraining, install the pinned environment in `experiments/README.md`, then run `bash experiments/verify_archive.sh`. It reconstructs cases from the shipped traces and compares the recomputed contrasts, case effects, and selected summaries byte for byte. For fresh training instead, run `bash reproduce.sh work/reproduction 4` from `experiments/`.

See `presentation/README.md` to regenerate the figures and tables from the measured results. To rebuild only the PDF from the shipped LaTeX sources and display assets, run `bash paper/build.sh` from the root with TeX Live, `latexmk`, and BibTeX installed. It writes `paper.pdf` offline without rerunning any experiments.
