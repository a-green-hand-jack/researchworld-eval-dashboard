# How Much Targeted Improvement Does It Take to Lead a Multitask Benchmark?

A score-budget audit of fixed-rival first place under alternative aggregation rules, using the public HELM MMLU and Open LLM Leaderboard snapshots. The study does not train models or infer training costs from scores.

- **Paper.** `paper.pdf` is the built document in the release. `manuscript/paper.tex` is its LaTeX entry point, with bibliography in [`bibliography/references.bib`](bibliography/references.bib) and the official NeurIPS 2026 style in [`template/`](template/). The PDF uses the venue's anonymous review format; it is not a venue submission.
- **Reproduce the audit.** Start with [`analysis/README.md`](analysis/README.md) for dependency versions, acquisition and SHA-256 verification, commands, timing and output schemas. Source score artifacts are fetched from their publishers. The version's `delivery-*.tar.gz` attachment includes the materialized compressed case and roster outputs and the approved PDF. A raw Forgejo source ZIP carries only Git LFS pointers for the ledgers. If using a Git checkout instead, install Git LFS and run `git lfs pull` before reproducing displays or checking the exports.
- **Regenerate figures and tables.** [`exhibits/EXHIBITS.md`](exhibits/EXHIBITS.md) maps each display to its exact inputs and generation command.

When running both replay examples in `analysis/README.md`, keep the output trees separate: use `work/quick/primary` for both `audit.census --out` and `audit.check_export --results` in the quick example, then `work/replay` for `audit.reproduce --out` in the full example. The examples can share the source cache.

**Trace the worked reversal.** In `analysis/results/primary/hf-grid-visibility-cases.jsonl.gz`, select `margin_grid_pattern == "both"` and order by baseline macro-mean competition rank (from `hf-cases.jsonl.gz`, joined by `id`). The first is `MaziyarPanahi_calme-2.1-rys-78b_bfloat16`. The main-text minimum caps are `fronts.mean` and `fronts.median` at indices 2 and 6 in that case row, converted from exact unit scores to percentage points and rounded for display; the decisions use the exact values.
