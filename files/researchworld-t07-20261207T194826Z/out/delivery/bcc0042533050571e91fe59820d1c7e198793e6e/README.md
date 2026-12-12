# The Precision Cost of Unbiased Scoring on Sparse LLM Benchmark Panels

This bundle contains the anonymous paper, analysis code, and lossless predictions used to estimate full benchmark scores and rank loss from sparse panels of stored binary responses.

- **Paper:** The release includes `paper.pdf`. To rebuild it from source, run `bash paper/build.sh` from this directory with TeX Live, `latexmk`, and BibTeX installed. The entry point is [`paper/main.tex`](paper/main.tex).
- **Reproduce the results:** See [`reproduce/README.md`](reproduce/README.md) for the CPU-only rerun from pinned inputs and the faster reanalysis from the released case ledgers. For a Git checkout, run `git lfs pull` first to materialize the archived trials and numerical exports.
- **Regenerate the exhibits:** The command and inputs are in the [exhibit recipe](figures/HANDOFF.md#recipe-checks-and-proof-status). [`reproduce/SOURCE_INDEX.md`](reproduce/SOURCE_INDEX.md) maps numerical exports to the functions that produced them.