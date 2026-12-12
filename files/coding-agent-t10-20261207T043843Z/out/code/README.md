# Fixed-score finite-population audits — reproduction package

**论文**：`paper/paper.pdf`；LaTeX 主文件 `paper/paper.tex`。**复现代码与原始运行记录**：下文。研究限定于固定有限总体中的二元标签比例，以及对该总体的简单随机无放回审计。每次重复抽样内，所有方法使用完全相同的分数和已揭示标签。

## Quick start

Use x86-64 Linux, CPython 3.11 (tested 3.11.2 as recorded in `runs/identity.json`), and TeX Live with `pdflatex`, `bibtex`, `latexmk`, `texlive-latex-extra`, `texlive-science`, and the T1 Times/CM fonts. Tested with pdfTeX 1.40.24 (TeX Live 2022/Debian). All commands start in the extracted artifact's root:

```bash
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash reproduce.sh report       # validate raw runs, rebuild every display and PDF
bash reproduce.sh full replay  # regenerate predictor, all runs and paper into a clean run tree
```

`report` is an offline replay once dependencies are installed. `full` never overwrites provided raw shards; use another destination if `replay` already contains runs. The final `paper/paper.pdf` is rebuilt in both modes. `PYTHON` can select a Python executable path; `WORKERS` overrides the default 3 CPU workers without affecting seeds. The entry point fixes numeric-library threads to one. For just compiling the existing LaTeX source, run `(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex)`.

## Inputs, roles and reproducibility

- **Wine Quality:** Cortez, Cerdeira, Almeida, Matos, and Reis, UCI Machine Learning Repository, data set 186, DOI `10.24432/C56S3T`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original download is included as `data/winequality.zip`; restore it, if needed, with `curl -fL https://archive.ics.uci.edu/static/public/186/wine+quality.zip -o data/winequality.zip`. SHA-256: `3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4`. Both red and white CSVs are used without filtering. The binary transformation is `quality >= 6`, using only the chemical features and wine color to predict it.
- **Wine model:** fit once from training rows (seed `50483`, permutation by color, first floor(one third) for training; 2,165 training, 4,332 remaining), using the fixed parameters in `freeze_wine`. The same fitted predictor is used for the entire Wine analysis. Omit training rows from all audit inputs. Randomization is over held-out row indices, not chemical lineages: 592 held-out rows have a predictors-identical training counterpart (features and color). The intentionally stronger feature-disjointness audit fails; this precludes a novel-pattern generalization claim, but does not affect design-based conditional inference on the fixed frame.
- **Synthetic:** no download. `experiment.py:synthetic` declares the fixed group totals and integer labels, with audit draws from the corresponding multivariate hypergeometric law. The lock is `PROTOCOL.md`; `AMENDMENTS.md` records the addition of the exact PPI betting baseline *after* production v1. No revised hypotheses were presented as preregistered.
- **Audit draws:** SeedSequence `[20261207, cell_index]`, the zero-based order in `experiment.py:CELLS`; smoke namespace `30261207`. Bet uses the same draws and randomizes revelation order with SeedSequence `[20261207, cell_index, 87615]`. Each run record encodes its cell, ordering convention, run fingerprint, and interval endpoints. Audit repetitions are independent within cells, paired across methods, and conditional on the frame; Wine subsets share a predictor and are not independent populations.
- **Runtime:** Intel Xeon Gold 6230 CPU, four-CPU quota and 16 GiB RAM allocation; three worker processes. Original sweep 31.0 s wall and 88 s process CPU (user+system); Bet replay 22.6 s wall and 62 s process CPU. The full clean rebuild including small enumeration and LaTeX took about 72 s wall, before dependency installation. Largest observed process RSS during the replay at 0.35 s sampling was about 346 MiB. Plan for a few minutes and 2 GiB of RAM with three workers; fast per-cell times are not claims about other hardware. No network model service or GPU is used.
- **Release reproduction:** all original and late raw `.npz` scientific shards compared byte-for-byte with the full clean replay in the same runtime, as did regenerated numerical CSVs and the placed PDF. Timing receipts differ. On a different runtime, tolerances of 5e-8 in mean widths or coverages are appropriate only after checking exact row counts, correct pairing, and that no conclusion/rounded display changes. Exact guarantees in the paper refer to the mathematical procedure; floating-point inversion is exercised by exhaustive small-frame tests, not certified for arbitrary frame sizes.

## Artifact map

| Item | Producer and input |
|---|---|
| `runs/*.npz`, `runs/expected.json`, `runs/identity.json`, `runs/receipts.json` | `experiment.py` and `exact.py`; auditable v1 rosters, paired interval bounds, centers, bin counts and fallback flags |
| `bet_runs/*.npz`, `bet_runs/metadata.json` | `betting.py`; reruns each keyed original audit and compares both observed group counts, then inverts published bounded-residual betting tests |
| `results/summary.csv`, `results/contrasts.csv`, `results/diagnostics.csv`, `results/terminal.csv`, `results/endpoints.csv` | `reduce.py`, after exact shard-roster, fingerprint, checksum, sample count, and logical-range validation |
| `results/bet_summary.csv`, `results/bet_contrasts.csv` | `betting.py`; late comparator counts, Wilson MC intervals, and paired contrasts; only pointwise inference |
| Figure 1 (`paper/generated/bend.pdf`) | `displays.py` from `results/contrasts.csv`; 24 keyed marks with structural metadata |
| Table 1 (`width256.tex`), Table 2 (`coveragekey.tex`), Tables 3 and 4 (`fullwidth.tex`, `fullcoverage.tex`) | `displays.py` from `results/summary.csv` and `results/bet_summary.csv` |
| Text values (`paper/generated/numbers.tex`) | `displays.py` from the summary, contrasts, and diagnostics CSVs |
| NeurIPS 2026 official checklist | `checklist.py` fills the official questions from `sources/template/checklist.tex`, retaining headings and guidelines |
| `audit/` | run logs and skill audits; `audit_records.py` independently recomputes widths, coverage, Wilson bounds and paired effects; `test_exact.py` verifies exact inversion against brute-force reference. `skill_checks.sh` optionally runs additional pi-bundled checkers when their installation is present. |

`results/summary.csv` and `bet_summary.csv` contain raw count numerators and the MC intervals for every cell/arm, including those not printed with full endpoints. Shards use a zero-indexed audit row local to a cell; method order is encoded in each v1 shard. `width` is in fractions (multiply by 100 for percentage points). `saving=1-mean(candidate)/mean(reference)` is a relative fraction; negative means candidate wider. `lo97`, `hi97` are 97.5% pointwise MC bounds used for the locked two-cell family, not 97% coverage of scientific intervals. `fallbacks` counts logically valid returned intervals, not unresolved jobs. `centers` are deliberately absent (NaN) for exact intervals; `emp_var_post_complete` is conditional on the post-stratified Wald branch.

## Source and execution notes

Scientific reading was confined to direct downloads of the supplied starter papers: PPI arXiv:2301.09633v4 (mean and App. B/E.3/E.4), PPI++ 2311.01453v2 (power tuning), StratPPI 2406.04291v2 (stratified sampling/allocations), Cross-PPI 2309.16598v3 (training setup), and Active Statistical Inference 2403.03208v2 (label assignment). The official Wine dataset page was read for asset attribution. No search for the restricted paper or its topic, authors, or results was performed; no prohibited source was encountered. No other dataset or inaccessible comparator is silently substituted. Exact continuous-mean, unknown/unequal-propensity, and adaptive-partition comparisons remain outside scope.

The [NeurIPS 2026 Call for Papers](https://neurips.cc/Conferences/2026/CallForPapers) linked the official [formatting archive](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), whose SHA is `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. The archive specifies nine counted pages with references, technical appendix and checklist excluded. The manuscript is anonymous main-track format, not submitted. Third-party template and dataset are credited separately; dependencies retain their own licenses. See `LICENSE` for the new code.

Development issues are retained in `audit/`: the smoke launch wrapper was changed from unavailable `/usr/bin/time` to shell `time`; the first paper build missed `xcolor` for official answer macros; and the first isolated replay lost its virtualenv by resolving the interpreter symlink, fixed before clean replay. These were setup/build failures, not failed scientific runs. All 27 cells and ten arms finished. The predicted exact gain was not universal: at the smallest sharp-cell budget F4 did not improve HG, and F4 was wider in every Wine replay. Wald undercoverage and overconservative exact intervals are preserved rather than filtered.
