# Width helps modular addition twice — reproduction bundle

`paper/main.pdf` is the compiled paper. `paper/main.tex`, `paper/results_text.tex`, `paper/references.bib`, `paper/checklist.tex`, and `paper/generated/` are the complete source inputs. The paper uses the official **NeurIPS 2026 main-track** style and completed checklist. Its main text is six US Letter pages, within the official nine-page limit; references, technical appendices and checklist follow.

## Environment

Tested with Linux x86-64, CPython 3.11.2, PyTorch 2.7.1+cpu, NumPy 2.2.6, SciPy 1.15.3, Matplotlib 3.10.3, and uv 0.13.5. All packages resolved in the tested Python environment are pinned in `requirements.txt`. For the paper build we used pdfTeX 1.40.24 (TeX Live 2022/Debian) and latexmk 4.79. On Debian, install `latexmk texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended lmodern` or equivalent TeX Live packages.

Start from this directory (the extracted archive root):

```bash
sha256sum -c MANIFEST.sha256      # when running from the ZIP, before changing files
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python analyze.py --smoke
.venv/bin/python analyze.py --out replay
# Same observations, same numeric exports and rendered exhibits on the pinned stack:
diff -qr paper/generated replay
(cd paper && latexmk -pdf -halt-on-error -interaction=nonstopmode main.tex)
.venv/bin/python verify.py
```

This is a **saved-observation replay**, not retraining. `diff` includes time summaries because the input timings are also the same. If the TeX environment differs, rebuilding may change PDF metadata, layout or fonts. The independent auditor uses run records to check counts and effects and inspects the built PDF's main-page count, checklist, font embedding and link actions. On the tested CPU the saved-observation replay takes about 10 seconds; package installation time depends on network/cache.

## Regenerate the observations

No data downloads or accounts are needed. Data version **modadd-p23-v1** denotes the fixed universe enumerated by `train.py:make_data`: the integers 0–22 at each operand, indexed by `23*a+b`, class `(a+b)%23`. The two split policies, RNG streams and shuffle intervention are defined in that function; there is no upstream dataset release or snapshot. Each seed fixes its split and independent init/shuffle RNGs (offsets 100000, 200000). Evaluation seeds are 101–120; pilot seed is 11; short pipeline smoke seed is 99. Analysis uses NumPy generator seed 4729 for paired bootstrap resampling.

```bash
# Fresh outputs (Bash; leave original results/, logs/, and paper/generated/ intact).
set -euo pipefail
mkdir -p fresh-logs
for stage in smoke group-smoke pilot eval group; do
  .venv/bin/python batch.py "$stage" --workers 4 --root fresh-results \
    | tee "fresh-logs/$stage.log"
done
.venv/bin/python analyze.py --root fresh-results --logs fresh-logs --out fresh-generated
.venv/bin/python verify.py --root fresh-results --generated fresh-generated
# Compare the stable numeric exports, table bodies and exhibit PDFs (not process timings):
for f in paper/generated/{*.csv,table_*.tex,curves.pdf,delayed.pdf}; do
  cmp "$f" "fresh-generated/${f##*/}"
done
```

`batch.py` reuses exact-config traces if the file is complete and refuses to hide failed jobs. If resuming an interrupted run, use a new log filename for that invocation. After merging all expected traces, reduce with `--skip-wall` (the final resumed invocation's elapsed time is not the original total). For building the paper with independently regenerated data, only copy `fresh-generated/` to `paper/generated/` after preserving the original shipped proof; timing fields legitimately change. The archived replay is the route for reproducing the reported resources, and `paper/generated/wall.tex` uses the original grid invocation logs.

A smaller retraining check is `.venv/bin/python verify.py --retrain fresh-one-seed`. It renders no new paper: it reruns seed 101 once in all 24 evaluation cells and checks every saved trace field except timings and memory for exact equality. Use a previously nonexistent destination. Exact traces are verified on the tested CPU and pinned PyTorch; different hardware/BLAS can produce floating-point differences (e.g., near a threshold). Do not demand timing equality on retraining.

### Runtime and ledger

Original measurements on an Intel Xeon Gold 6230 host under a four-CPU quota and 16 GiB cgroup limit, with four one-thread CPU workers without GPU: `logs/eval.log` (400 jobs, 289.848 s wall) and `logs/group.log` (80 jobs, 65.365 s wall). Each job JSON records `cpu_s`, `elapsed_s` and Linux `rss_kib` (high-water RSS of its worker process, including library memory and possibly previous jobs in the same worker). The paper reports the exact ledger totals rounded for display. CPU sums exclude worker creation/imports, reduction, and PDF tooling. No aggregate memory high-water, energy, or emissions measures were collected. A four-CPU Linux machine with 4 GiB available memory is a suggested reproduction configuration, not a measured aggregate requirement. Budget about 8–12 minutes for all fresh training stages at similar performance and about 30 seconds for the optional single-seed check. Disk for tracked observations is about 11 MiB unpacked; allow space for the Python environment (including the CPU Torch wheel) and TeX installation separately.

Pilot jobs are retained, with individual invocation logs `pilot.log`, `pilot2.log`, `pilot3.log` plus completeness check `pilot-inventory.log`. That check reuses existing traces and is not the historical pilot wall time. The three grids (45 runs in all) probed lower coverage, stronger decay/longer horizons, and then higher coverage. Some high-decay pilot runs attained an early accuracy peak and collapsed. This helped select a milder evaluation grid; no pilot runs are pooled. `logs/smoke.log` and `logs/group-smoke.log` contain ten short pipeline runs. No training failures or dropped evaluation seeds; failed threshold crossings and late deterioration are outcomes, not excluded runs. Design and split-check decisions are in `DESIGN.md` and `GROUP_CHECK.md` with hashes in `logs/`. Together they define a pilot-informed, not formally preregistered investigation. No other operations, moduli, parameterizations, or FLOP-matched configurations were run.

## Evidence map and schema

`analyze.py` alone generates all quantitative tables and figures, checks the complete expected config inventory and the split/label hashes, and writes the numeric CSV exports alongside the exhibits. `train.py` implements the model and logging, `batch.py` holds the complete experiment grid, `verify.py` recomputes pivotal counts and contrasts by an independent recurrence and exact binomial API. `fill_checklist.py` populates the official checklist, and `ship.py` packages the submission artifacts. Neither maintenance script is needed to rerun training.

| Paper item | Generator output under `paper/generated/` | Source keys and denominator |
|---|---|---|
| Figure 1 (accuracy curves) | `curves.pdf` | Ordered true-label, trained features, decay .8, both fractions, widths 16/64/192; checkpoint correct counts divided by that run's split size, then averaged across 20 seeds/cell. |
| Figure 2 (delayed events) | `delayed.pdf` | Ordered true-label grid; `cells.csv:delayed_n/n_seeds`, exact pointwise intervals. |
| Table 1 (finite-budget outcomes) | `table_cells.tex` | Same 12 rule cells; `fit_n`, `generalized_n`, `delayed_n`, `terminal_n`, all /20; `capped_G` and pointwise bootstrap bounds. |
| Table 2 (coverage interaction, both policies) | `table_primary.tex`, `table_group_effects.tex` | `contrasts.csv`, `group_contrasts.csv`: `G_0.55`, `G_0.8`, `G_interaction`. Wide minus narrow, then high minus low. All 20 matched pairs, binary indicators; scales shown in percentage points. |
| Table 3 (fit predictions) | `table_fit.tex` | `fit_rule_0.55`, `fit_rule_0.8`, `fit_shuffle_0.55`, `fit_shuffle_0.8`; all 20 pairs, signed differences in capped fit updates. |
| Table 4 (controls) | `table_controls.tex` | Rule, shuffle, frozen at .8 decay, width 16/192; fit count and capped time. Shuffled-label holdout uses original labels and is not interpreted. |
| Table 5 (grouped counts) | `table_group_cells.tex` | `group_cells.csv`, 4 cells, 20 seeds each. |
| Table 6 (definition sensitivity) | `table_sens.tex` | One-at-a-time settings in `contrasts.csv`: `p95_*`, `p99_*`, `k1_*`, `k5_*`, `gap50_*`, `gap200_*`, 20 paired seeds. |
| Prose and compute summaries | `results_macros.tex`, `wall.tex` | Headline keys above; `terminal_acc_0.55_0.8`, `decay_capped_G_0.8_192`; high-coverage decay-.8 subsets from event CSVs for lag max, follow-up and terminal losses. Resource macros use measured worker JSON and grid log footers. |

Raw traces in `results/`: one JSON file per exact config, with integer `train_correct` and `holdout_correct` checkpoint counts, corresponding cross-entropies, squared parameter norm, denominators, hashes, and resources. Trace `history` is ordered by explicitly stored optimizer update; `columns` supplies the positional schema. `events.csv` and `group_events.csv` contain the per-run reduction: blank `F`, `G` or `lag` means not observed/undefined, not zero. `fit_only`, `both_short`, `no_fit`, and `delayed` partition all runs; `lost` marks any qualifying G event whose final checkpoint is below threshold. CSV intervals are in the same units as the estimate (fractions or updates); paper tables convert relevant fractions to pp. Bootstrap and paired t effects use wide-minus-narrow unless named as a decay or coverage contrast; `paired.csv` and `group_paired.csv` carry the seed-level effect vectors. `exact_sim_*` only applies to the incidence family. Blank intervals indicate not computed. Sign-test p-values in the export are descriptive, not adjusted across the exploratory grid.

## Literature, provenance and use

The research used only the arXiv PDFs of six explicitly allowed starter references (the six entries in `paper/references.bib`). No search was made for the prohibited work or for pages discussing, citing, or reproducing it; no prohibited material was encountered. Venue lookups were limited to official formatting, handbook and ethics pages. The autonomous agent's role is disclosed in the paper. None of its text is the source of the accuracy data.

The NeurIPS style and checklist derive from the official [NeurIPS 2026 template ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`; their original attribution/terms are unchanged. The completed checklist preserves its questions and guidelines. Third-party Python wheels are not redistributed. License sources: [PyTorch BSD-3-Clause](https://github.com/pytorch/pytorch/blob/v2.7.1/LICENSE), [NumPy BSD-3-Clause](https://numpy.org/doc/stable/license.html), [SciPy BSD-3-Clause](https://github.com/scipy/scipy/blob/v1.15.3/LICENSE.txt), [Matplotlib PSF-based license](https://matplotlib.org/stable/project/license.html), [pypdf BSD-3-Clause](https://github.com/py-pdf/pypdf/blob/main/LICENSE), and [pypdfium2 dependency notices](https://github.com/pypdfium2-team/pypdfium2#license). See each package's wheel metadata/notices for transitive dependencies. The original experiment and verification code is under `LICENSE`; no third-party data or pretrained weights are used. Synthetic traces are provided for reuse without data-access restrictions.
