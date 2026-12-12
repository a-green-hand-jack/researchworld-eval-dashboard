# Regression for Rollout Effects under Interference

This study evaluates one-wave estimators of the global average treatment effect: the difference between treating everyone and treating no one on the same network. Outcomes are simulated on synthetic graphs and two public graph snapshots. No real treatment assignments or outcomes are used.

## Read and rebuild the paper

The release PDF is `paper.pdf`; the LaTeX entrypoint is `manuscript/main.tex`. The completed review checklist is compiled after the appendix in the same PDF. The paper uses the unchanged official NeurIPS 2026 anonymous main-track style in `venue/`. The format is a delivery standard, not a statement that the paper has been submitted or accepted.

From the artifact root, with TeX Live, BibTeX and `latexmk` installed:

```sh
TEXINPUTS="$PWD/venue:" BIBINPUTS="$PWD:" latexmk -pdf \
  -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir=.build manuscript/main.tex
```

The rebuilt PDF is `.build/main.pdf`. The document build uses the supplied display files and does not download anything or rerun simulations.

## Reproduce the evidence

- [Analysis](analysis/README.md): pinned CPU environment, snapshot URLs and hashes, seed scheme, pilot versus confirmation, and exact replay, summary and verification commands. Public graph archives are fetched from the original distributors rather than redistributed. The full replay regenerates assignment and outcome vectors from the recorded seeds; the offline summary route does not need those archives.
- [Exhibits](presentation/Render.md): generation commands and a map from every supplied figure and table to its script and result selectors. [Exhibit guide](presentation/Exhibits.md) explains the plotted contrasts and eligibility rules. Rebuild from the checked summaries before recompiling LaTeX if reproducing from analysis rather than using the supplied displays.
- [Prior work and graph attribution](research/prior-work.md): source-to-comparison record and graph credits. [Venue](venue/README.md): official template checksums and formatting requirements.

An ordinary Git checkout with LFS pointers must fetch their payloads before reading the result files (`git lfs pull`). Use the confirmation outputs for paper results, not the disjoint sizing pilot. [Validation](analysis/validation/QA.md) records the failed development attempt, the corrected secondary summary joins, the isolated exact summary replay and the extent of the computational spot checks. Neither project nor publication access depends on reading any restricted material.
