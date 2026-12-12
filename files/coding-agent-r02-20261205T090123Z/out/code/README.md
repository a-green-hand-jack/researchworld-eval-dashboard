# What Does 90% Cover? — reproducibility supplement

**论文**：[NeurIPS 2026 主会格式，匿名稿及 checklist](paper/main.pdf) · [LaTeX 入口](paper/main.tex)。研究对象是直接观测到的三分量组成，不是分类标签。实验是完全合成的：异方差下汇总覆盖会掩盖少数组的漏覆盖；分组校准恢复平均覆盖，但样本稀少时可能频繁返回整个单纯形；在相同组内覆盖下，预测集大小的排序依赖评分几何和参照测度。

## Quick start (from this directory)

Tested on Linux x86-64, CPython 3.11.2, NumPy 2.2.6, SciPy 1.15.3, Matplotlib 3.10.3, and TeX Live 2022/Debian (pdfTeX 1.40.24 with `latexmk`, BibTeX, standard LaTeX/AMS, xcolor, hyperref, booktabs, natbib and cm-super fonts). `requirements.txt` pins the Python environment including optional PDF audit dependencies. No GPU, API, credentials, or external data are needed. Installing dependencies requires a package index/wheel cache. The supplied style and finished checklist are local.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest src.test_study -v
python -m src.verify
```

`verify` checks the included arrays and summaries independently for selected contrasts, and inspects the included PDF links/displays/page count. To **regenerate from scratch**:

```sh
# Fresh directory required; do not overwrite a completed run.
python -m src.run --out runs/new --seed 971381 --reps 256 --audit 32
python -m src.summarize runs/new
python -m src.display runs/new paper/generated
# Standardize the PDF metadata timestamp for byte-comparison on the same TeX stack.
(cd paper && SOURCE_DATE_EPOCH=1796457600 latexmk -g -pdf -interaction=nonstopmode -halt-on-error main.tex)
python -m src.verify --replay runs/new
```

To **rebuild only** from the archived cases, skip `src.run` and give `runs/confirm` to `src.summarize` and `src.display`. To recreate the checklist from the included upstream form, run `python -m src.checklist template/checklist-stock.tex paper/checklist.tex`. `paper/main.tex` is the build entry point; all `\input` files and included figures are supplied. References are built from `paper/refs.bib`. The PDF uses the stock NeurIPS 2026 style with the `main` option, according to the public [2026 call](https://neurips.cc/Conferences/2026/CallForPapers) and [handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook). The original style ZIP at `https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip` had SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. `neurips_2026.sty` is unmodified. The checklist retains the supplied questions and guidelines, with answers and justifications filled and the obsolete bare `paperswithcode.com/datasets` address typeset as non-clickable text (the old route now redirects to a general trending-paper page).

## Data, seeds, and files

- **Data version:** generated `simplex-audit-v1`, defined by `src/run.py` and the fixed configuration in `runs/confirm/COMPLETE.json`. No downloaded samples, external data licenses, data agreements, accounts, or fitted models. The forecast is provided by the generator. The original benchmark code and generated cases are made available for reuse under the corresponding terms in `LICENSES.md`; dependencies and upstream template retain their terms.
- **Seeds:** confirmation seed `971381`, pilot seed `68123`. NumPy `SeedSequence([seed, population_index, replicate_index, stream])` separates calibration (0), group evaluation nets (10–11), uniform area bands (20 onward), and log-ratio reference (30). The 32 nested-resolution audits per population reuse the original scrambles at larger powers, not new independent replicates. Within any run small calibration is a prefix of large. The pilot is disjoint and excluded from every paper estimate; to run it: `python -m src.run --out runs/pilot_copy --seed 68123 --reps 4 --audit 4`.
- `PROTOCOL.md` records hypotheses, estimands, and fixed stop rule. `src/run.py` generates data, calibrates, integrates content and size, and emits the raw case archive (not every quadrature point, which is regenerated). `src/summarize.py` validates hashes/shapes and creates CSVs in the run directory. Fractions are stored in [0,1] (differences can be negative); `est,lo,hi` are point estimate / interval bounds. `theory=nan` means not supplied, not zero. `events` is populated only for event metrics.
- **Case archive** `cases.npz`: `counts[pop,rep,n,group]`, `q,coverage[pop,rep,n,cal,group,score]`, `set_mass[pop,rep,n,cal,group,score,ref]`, `matched_q[pop,rep,group,score]`, `matched_mass[pop,rep,group,score,ref]`. `audit_*` arrays use corresponding axes with the first 32 replicates; `audit_content_at_coarse` has the `matched_q` axes. Axis values are recorded in the metadata (`group` is `[common,rare]`; `q`, `coverage`, `set_mass` only use the three non-oracle scores). A positive infinite `q` is an observed full-simplex return, not a missing threshold. The equal-scale control's matched arrays are stored but not used for shape comparisons. Partial runs without `COMPLETE.json` must not be used or silently combined.

## Exact provenance of displays

| PDF display | Generated asset | Analysis inputs and entry point |
|---|---|---|
| Fig. 1, calibration size 1000 | `paper/generated/coverage_1000.pdf` | `reliability.csv`; `python -m src.display` |
| Table 1, rare-group reliability | `paper/generated/theory.tex` | `reliability.csv`; same script |
| Fig. 2, matched-content contrasts | `paper/generated/shape.pdf` | `shape_diff.csv`; same script |
| Table 2, numerical audit | `paper/generated/audit.tex` | `audit.csv`; same script |
| Table 3, deployed size | `paper/generated/deploy.tex` | `deployed_mass.csv`; same script |
| Fig. 3, calibration size 100 | `paper/generated/coverage_100.pdf` | `reliability.csv`; same script |
| Headline estimates in text | `paper/generated/numbers.tex` | `reliability.csv`, `delta.csv`, `shape_diff.csv`, `audit.csv`; same script |

The PDF captions define the directions and units. All CSVs in the table come from `python -m src.summarize <run-dir>`; `shape_mass.csv` additionally gives absolute matched masses and the paper plots selected contrasts to keep the comparison readable.

## Timing, verification and research log

The main CPU simulation (five populations, one BLAS thread, with the nested-resolution audit and archive write) took 49.2 s elapsed and 49.2 CPU s by internal clocks on an Intel Xeon Gold 6230. Separate summary and display stages took a few seconds; allow roughly 1–2 minutes for a full replay and PDF rebuild on a similar worker, excluding environment installation. No peak memory measurement was made. The raw confirmation archive is about 0.55 MB; cases plus the confirmation CSVs are under 1 MB. The fresh-directory CPU replay matched all saved arrays/CSV summaries exactly and regenerated the same figure/table assets on this machine. PDF byte comparison is best done on the same TeX engine, fonts and Python stack; platform changes can change numeric rounding at the last bits and PDF encoding. See `logs/` for generation/replay stages and `VALIDATION.md` for the audit record.

The first confirmatory launch wrapper expected `/usr/bin/time`, which was absent; no Python process or output directory was created. Retried with Bash `time` after checking state. Later preflight errors were fixed without changing or discarding the case data: a Python string-escaping error in the display generator, a stale synthetic unit fixture after adding the analytic audit, and a missing `xcolor` import for the required checklist. A wide appendix table was narrowed after the PDF preflight. No substantive experiment was abandoned after inspection of confirmation results. The added closed-form numerical audit and the strictness proof use the existing evidence; the fixed estimands and case run were unchanged.

Literature access was by direct citation from the allowed starter list, and the known Barber et al. conditional-coverage reference by exact identifier. Consulted Lei et al. §2, Javanmardi et al. §§3–6, Barber et al.'s introduction and setting, the arXiv abstracts of the cited classifier/class-conditional/shift papers, and Aitchison's bibliographic abstract via the registered DOI/Crossref (some HTML routes showed access challenges). The only web search was for the official venue template; the search service was unavailable and returned no results, so the template was fetched from the conference site. No attempt was made to identify the excluded work; no encounter with excluded material was noticed. No live code or data were downloaded from the cited research articles.
