# Evidence exhibits: fixed-cohort prediction audits

Run from the delivery repository root, with the registered and follow-up analysis outputs checked out (if needed, `git lfs pull`) or independently regenerated as documented in `analysis/README.md` and `analysis/FOLLOWUP.md`. In the reproduction environments, install the additional rendering dependencies, then regenerate the exhibits:

```sh
python -m pip install -r exhibits/requirements.txt
python exhibits/generate.py
python -m unittest discover -s exhibits -p 'test_*.py'
```

Python 3.11.2 was used for exhibit generation. Once the summary files were available, generation took about 5 seconds wall time on the study CPU sandbox (a measured 4.7-second run, excluding package installation and analysis). The generator reads analysis artifacts, never unobserved cohort labels, and uses no random seed. It verifies the registered cell and method grid, estimate units, paired sign, coverage denominators, and clean/dirty accounting before writing. The tests use arbitrary fixtures in temporary directories, never paper data. `--source` points to an independently regenerated registered summary directory, `--followup` to its corresponding separate follow-up CSV, and `--out` to a scratch output directory if desired. The master TeX include always addresses the delivery paths under `exhibits/`.

## Regeneration map

| Exhibit | Data source under `analysis/` | Rendering stage |
| --- | --- | --- |
| `public.pdf` | `results/{cells,methods,paired}.csv` | `generate.py` → `public.py` |
| `synthetic.pdf` | `results/{cells,arms,paired}.csv` | `generate.py` → `mechanism.py` |
| `cohorts.tex` (`tab:cohorts`) | `results/cells.csv` | `generate.py` → `tables.py` |
| `clean-counts.tex` (`tab:clean-counts`) | `results/cells.csv` | same |
| `public-results.tex` (`tab:public-results`), `synthetic-results.tex` (`tab:synthetic-results`) | `results/{cells,methods,paired}.csv` | same |
| `arm-results.tex` (`tab:arm-results`) | `results/{cells,arms,paired}.csv` | same |
| `rare-zero.tex` (`tab:rare-zero`) | `results/{cells,rare_counts}.csv` (zero-audited-smaller-stratum subgroup) | same |
| `same-floor.tex` (`tab:same-floor`) | `followup_results/followup.csv` (fresh phase-2 audits, not part of the registered results) | same |
| `scaling.tex` (`tab:clean-scaling`) | `results/validation.json` (deterministic sequence) | same |

`tables.tex` is the master appendix include: use `\input{exhibits/tables}` at top-level, with `booktabs` and `longtable` loaded. It supplies numbered tables and captions, not the appendix section heading. Analytic proof displays, including the exact width witness, are in the manuscript, not generated here. The full rare-count and outcome-specific results, absolute width MC intervals, and exact-law validation outputs not duplicated in the paper tables remain in the analysis artifacts above.

## How to read the displays

- **Public audits.** One row per fixed cohort and audit budget, with 8,000 paired draws per row. Width difference is `mean(width(reference) − width(clean priority))` in prevalence percentage points (positive means priority is shorter). The matched centered comparison has its own labeled x-scale so its smaller effects and intervals remain visible beside the practical marginal references. Coverage uses one shared scale with the nominal 95% line. Whiskers show pointwise 95% Monte Carlo intervals, paired for width differences. The rightmost column is the observed clean fraction; `<0.1%` denotes a positive observed fraction rounding to 0.0% at one decimal, not zero observed audits. Exact conditional and marginal guarantees refer to different sampling spaces. The panel-separated paired-width/coverage presentation extends the width/coverage comparisons in the supplied [PPI Fig. 1 and Table 2](https://arxiv.org/pdf/2301.09633) and [PPI++ Figs. 4–5](https://arxiv.org/pdf/2311.01453) to this finite audit experiment.
- **Synthetic mechanism.** All seven frozen 512-row cohorts at `n=16`, the smallest budget chosen in advance for this display to expose low-fraction and unaudited-stratum behavior. There are 4,000 paired draws per row. The bars are the clean and dirty event-weighted contributions to the paired mean width difference from centered exact. Same-sign terms stack; opposite-sign terms diverge. The marker is their sum, not a third contribution. Whiskers are pointwise paired 95% Monte Carlo intervals for that sum. The display does not isolate individual algorithmic changes, and the validity guarantee is not conditional on agreement or disagreement. The appendix includes the larger budgets and the matched diagnostics.
- **Appendix.** Widths and paired differences are in prevalence percentage points unless explicitly noted; coverage is in percent. Intervals in brackets describe pointwise Monte Carlo uncertainty (exact binomial for coverage, Student-t for paired means). Exact design probabilities and deterministic calculations are labeled and have no MC interval. Full results at matched nominal levels are not comparisons at equal attained coverage. Zero-width and fallback counts are taken from the analysis summary (zero width means at most `1e-14` in prevalence-proportion units).

## Placement and checks

Use `exhibits/public.pdf` and `exhibits/synthetic.pdf` at full NeurIPS 2026 single-column `\linewidth` (5.5 in, 396 PDF pt), without cropping. PDF assets contain embedded, searchable TrueType lettering; `layout.py` checks a 9.0 PDF pt minimum at placement and rejects text outside the canvas. The delivered figures use 9.5 PDF pt. Tables use the template's `\small` (9 TeX pt, about 8.97 PDF pt); do not scale. The raw analysis CSVs retain precision beyond the typeset rounding.
