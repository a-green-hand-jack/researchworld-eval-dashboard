# Few-item LLM benchmark prediction

**Paper:** [`paper/main.pdf`](paper/main.pdf) (NeurIPS 2026 Main Track review format, not submitted), [`paper/main.tex`](paper/main.tex), [`paper/checklist.tex`](paper/checklist.tex). The paper reports original CPU replays, not new LLM runs.

At 50 queries on the fixed high-scoring cohorts, uniform JACK gave **3.77 pp MAE**, versus **4.51 pp** for the uniform mean and **3.66 pp** for same-sample Ridge-AIPW. The paired AIPW-minus-JACK difference was **−0.106 pp** (95% replay interval **[−0.143, −0.068]**). JACK is unbiased over randomized item selection, but the deletion increased mask-to-mask variability and did not reduce MAE versus this stronger baseline. Source-difficulty stratification reduced plain-mean MAE by **0.66 pp** on these cohorts. These are replay results conditional on the provided archives, not forecasts for future LLM families.

## Start here

```sh
cd /work                         # or the extracted bundle directory
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./reproduce.sh paper              # archive-ledger -> metrics -> assets -> PDF
./reproduce.sh full               # verify/acquire data, refit every arm, regenerate paper
```

- Tested on Linux, CPython 3.11.2, NumPy 1.26.4, SciPy 1.13.1, scikit-learn 1.5.2, joblib 1.4.2, pandas 2.2.3, matplotlib 3.9.2. Exact dependencies including transitive versions are in [`requirements.txt`](requirements.txt). The PDF build uses `latexmk`, pdfTeX (tested on TeX Live 2022/Debian), BibTeX, and standard LaTeX packages (Debian: `texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended cm-super latexmk`). PyMuPDF is used for review only.
- Both matrices and raw results ship with the full bundle. Once Python/TeX are available the `paper` path needs no network. The `full` path also runs offline when all pinned data files are present. If missing, `code/acquire.py` downloads them from the pinned raw GitHub URLs and checks SHA-256 **before** `joblib.load`. Do not use untrusted `.jbl` files. See `research/data.sha256` for the complete input roster.
- Data source: `socialfoundations/benchmark-prediction` at **`55faff496947789f94e6b5908c77cbc3e84f81ad`**, license in `data/LICENSE.txt`, with Open LLM Leaderboard and HELM origins. Two upstream global model lists are preserved for provenance but not used for split allocation. Only the supplied per-benchmark leaderboard model name sidecars were used for namespace splits. HELM membership uses anonymous stable row numbers. We retain zero scores and use the exact equal-item mean of the archived columns, not a live leaderboard score.
- Refit: about **7 minutes wall / 12–13 worker-CPU minutes** on the release host (Xeon Gold 6230, 4 single-threaded workers). Reserve about **10 minutes** on similar hardware including tables and PDF, or longer on a laptop. Analysis-only build typically takes **under a minute**. The maximum observed release worker RSS is in `results/raw/*.receipt.json` (shared run aggregate resources in the paper). Jobs: `JOBS=2 ./reproduce.sh full` lowers concurrency. `PYTHON=/absolute/path/to/python` selects a prebuilt environment. Full refits can change the reported runtime even when scientific results agree.
- Official review style comes from [NeurIPS 2026's call](https://neurips.cc/Conferences/2026/CallForPapers), [template archive](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. Only the official style and completed checklist are used, with the instructions removed as directed and one malformed relative link printed as plain URL text. Seven counted body pages; references, appendix, and checklist are separate.

## Experiment and evidence map

`research/plan.json` is the prescoring comparison/seed plan. Stable seeds come from NumPy `SeedSequence([64829, stream, benchmark_index, ...])`. Stream `11` draws model cohorts (index and block); `29` chooses source fit seeds (index, regime and block; frontier cached at block zero); `47` draws item priorities (index, regime and block). The underlying RNG is `default_rng` (PCG64). Budgets are 25, 50, 100; the same source split, target truth, masks (for selector-matched comparisons), and block seed are used for paired comparisons. Namespace and row grouping are proxies, not genealogically independent or chronological holdouts.

| Paper exhibit | Generator | Input / output |
|---|---|---|
| Figure 1: information flow | `code/render.py::flow` | `research/flow.json` → `paper/generated/flow.pdf` and text equivalent in `results/view_audit/` |
| Table 1: matched MAE, RMSE, Kendall | `code/render.py` | `results/analysis/summary.csv` → `paper/generated/main_table.tex` |
| Figure 2: task-level primary contrast | `code/render.py` | `results/analysis/contrasts.csv` → `paper/generated/forest.pdf` |
| Figure 3: query budget curves | `code/render.py` | summary and paired contrasts → `paper/generated/curves.pdf` |
| Table 2: data inventory | `code/render.py` | inventory → `paper/generated/data_table.tex` |
| Table 3: Spearman, close pairs, bias | `code/render.py` | summary → `paper/generated/secondary_table.tex` |
| Table 4: frontier per benchmark | `code/render.py` | summary and split diagnostics → `paper/generated/stress_table.tex` |
| Table 5: ridge sensitivity | `code/render.py` | summary and paired contrasts → `paper/generated/sensitivity_table.tex` |
| Numbers in text | `code/render.py` | full-precision ledgers/receipts → `paper/generated/numbers.tex` |

`code/analyze.py` creates all analysis CSVs from the saved NPZ shards and signed run revisions. `results/analysis/blocks.csv` is one method--budget--benchmark--replay row; `macro_blocks.csv` averages per-benchmark values within a replay block. `summary.csv` reports expected replay metrics, their between-replay SD, and contributing block counts, not per-model prediction intervals. `contrasts.csv` gives paired differences and pointwise intervals. `support.csv`, `split_diagnostics.csv`, and `frontier_by_target.csv` retain denominators and diagnostics. Source/target indices in raw records refer to deduplicated row positions (`raw` maps to original archive positions). Each query ledger is concatenated by budget and then panel (uniform, stratified, Anchor, IRT); targets in each `*_pred` array share that mask. Rank metrics use exact full correct counts and rounded prediction ties (12 decimals); close pairs are distinct scores no more than 2 pp apart.

To replay specific shards independently:

```sh
.venv/bin/python code/run.py --datasets bbh math --reps 2 --jobs 2 --out /tmp/jack-replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/test_methods.py
.venv/bin/python code/verify_release.py --compare /tmp/jack-replay
```

`--resume` is available on `code/run.py` for a matching compatible output directory; allow only one writer. If an interrupted shard has no valid matching `.receipt.json`, quarantine that shard and re-run it with the original plan and seeds. Do not use a resumed invocation's elapsed wall time as a full-replay timing observation.

## Provenance, failures, and scope

- Literature intake used direct URLs for the task's permitted starter papers (Anchor Points, tinyBenchmarks, metabench, reference-instance evaluators, active acquisition, benchmark prediction, HELM) and the Open LLM Leaderboard asset page. The pinned public data loader and baseline routines were consulted; no generic discovery search or citation-link traversal was used. No excluded material was knowingly encountered or accessed; the identity of the excluded paper was not sought.
- The first full run (exit 0) was **scientifically invalid for stratified AIPW/JACK**: a later stratum's observed-mean weights overwrote correction terms induced by earlier strata. A real multi-stratum refit and weight-sum check exposed the mismatch. The assignment was corrected to accumulation, the oracle extended, and all benchmarks rerun with the original model cohorts, masks, budgets, penalties and estimands. The uniform primary contrast was unchanged. The old results were excluded from displays. `code/repair_check.py` independently re-applies the amended formula to the original committed masks as an incident check; the frozen report uses the complete fresh run, not this patched ledger. A temporarily oversubscribed incident-audit job was canceled and relaunched single-threaded without changing results. The initial PDF preflight failed on the checklist's `\textcolor` (fixed by loading `xcolor`); the second exposed an overwide appendix table (fixed, then re-inspected).
- Ridge-AIPW matches the upstream paper's same-sample residual formula and published penalty. Random-Ridge uses exact observed totals and a ridge model for the remainder. Anchor and IRT baselines are named binary, per-matrix adaptations; original cross-task IRT/active policies, item text, subgroup-weighted official scores, temporal splits and true lineages were not tested. Neither formal unbiasedness nor a conditional 95% replay interval is a population guarantee. Every method shares the item-count budget, not necessarily CPU work or output-token cost.
- See [`research/verification.md`](research/verification.md) for the validation commands, outputs, and open inference boundaries. New scripts and manuscript report are separate from the upstream archive license notice.
