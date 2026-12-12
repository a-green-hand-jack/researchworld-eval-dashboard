# From Search Score to Fresh Score

The study evaluates the prompt selected by automatic search, comparing its score on the search questions with performance and decisions on a separate question frame.

- **Paper:** `paper.pdf` is built from the released sources. To rebuild it from the repository root, run `sh manuscript/build.sh` with TeX Live, pdfLaTeX, BibTeX, and latexmk. The entry point is [`manuscript/paper.tex`](manuscript/paper.tex); [`format/`](format/) holds the official NeurIPS 2026 style and upstream checklist.
- **Code and results:** Start with [`reproduction/README.md`](reproduction/README.md) for data and checkpoint acquisition, the pinned environment, inference, statistical replay, and resource accounting. The release archive includes the bulk result records directly. In a Git checkout, run `git lfs pull` before replaying the analysis.
- **Figures and tables:** [`exhibits/README.md`](exhibits/README.md) maps the displays to their scripts and source results. The rendering scripts are included. Commands in that guide that call tools under `$HOME/.agents/skills` document additional internal audits; those tools are not part of this bundle and are not needed to regenerate the displays. The paper build uses the included display assets and makes no network requests.

## Check an extracted release

From the extracted archive root, verify the shipped score products and real and synthetic replay products without downloading the model or dataset:

```sh
cd reproduction
sha256sum -c artifacts/checks/score_replay.sha256 && \
sha256sum -c artifacts/checks/real_replay.sha256 && \
sha256sum -c artifacts/checks/synthetic_replay.sha256
```

These checks verify the shipped files named in the inventories, not model regeneration. With the analysis environment installed, `./run.sh test` runs the bundled tests and `./run.sh verify-real-gap` checks the shipped score-gap replay. To check newly generated outputs instead, follow the `verify-generated-real-gap` instructions in [`reproduction/README.md`](reproduction/README.md).

This is a research deliverable formatted for review, not a NeurIPS submission or acceptance.
