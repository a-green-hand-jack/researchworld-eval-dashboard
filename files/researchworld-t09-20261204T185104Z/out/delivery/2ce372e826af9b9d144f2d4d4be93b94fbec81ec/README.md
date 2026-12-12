# Predicting the Experiment Is Not Predicting the Rollout

A study of global average treatment effect (GATE) estimation from a single randomized experiment on a known graph. `paper/main.tex` is the NeurIPS 2026 main-track manuscript; `paper/build/main.pdf` is the manuscript in the released bundle, not a committed file. The PDF includes the technical appendix and completed checklist. This is a research delivery, not a conference submission.

## Reproduce on CPU

Use Python 3.11.2, the exact versions in `requirements.txt` (on Linux x86-64 in the study), and Git LFS to download the committed result objects if cloning. Rerunning the simulation does not require those objects. Commands below are run from the repository root. Only the data download needs network. The paper uses `latexmk` 4.79, `pdflatex` (TeX Live 2022) and BibTeX with the official bundled `paper/neurips_2026.sty`.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m study.graphs data
python -m unittest study.test_audit -v
python -m study.sim main   --data data --output rerun/main   --workers 8
python -m study.sim flex   --data data --output rerun/flex   --workers 6
python -m study.sim stress --data data --output rerun/stress --workers 6
python -m study.bound      --data data --output rerun/bound --workers 6
python -m study.ensemble   --data data --output rerun/ensemble --workers 5
python -m study.preflight  --data data --output rerun/preflight --workers 2
python -m study.summarize --root rerun
python -m study.present --root rerun --out paper/fig
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build main.tex)
```

The base seed is `593162`; graph seed, design, replicate, and stream are combined through NumPy SeedSequence; separately indexed streams generate covariates, partitions, assignments, and Gaussian errors (see `study/sim.py`). The paired-bootstrap seed is `227132`. Suite definitions, exact fit rules and support tolerances are in code and the paper's appendix. `results/*/run.json` records the completed simulation settings and observed times. `--workers 1` gives the same scientific results on fewer cores but takes longer. Harmless roundoff and metadata of plots or Parquet containers can vary between systems. To regenerate only summaries and figures from the checked-in case files, use `python -m study.summarize --skip-pack && python -m study.present` instead. The CSV parser in the scripts treats the literal `null` as a mechanism label, not a missing value.

### Graph inputs and terms

| File | Official retrieval | Exact SHA-256 | Source/terms |
|---|---|---|---|
| `facebook_combined.txt.gz` (SNAP ego-Facebook) | [SNAP dataset](https://snap.stanford.edu/data/ego-Facebook.html) · [direct download](https://snap.stanford.edu/data/facebook_combined.txt.gz) | `125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7` | McAuley & Leskovec (NeurIPS 2012). The dataset page gives a citation but does not specify a license; we do not redistribute it. Last-Modified 2013-07-16 as recorded in the task's data manifest. |
| `socfb-Stanford3.zip` (Facebook100 Stanford3) | [Network Repository dataset mirror](https://nrvis.com/socfb-Stanford3.php) · [verified direct download](https://nrvis.com/download/data/socfb/socfb-Stanford3.zip) | `b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d` | Traud, Mucha & Porter (2012) and Rossi & Ahmed (AAAI 2015). The frozen task manifest (`data.md`, evidence dated 2026-10-27) reports Creative Commons Attribution-ShareAlike for the source repository and Last-Modified 2024-01-08 for the archive. We do not redistribute it. |

The original Network Repository pages (`networkrepository.com/socfb-Stanford3.php` and `networkrepository.com/policy.php`) were intermittently inaccessible in the review environment (HTTP 406 or 429). The mirror dataset page and archive responded, and the archive matched the frozen hash. The mirror policy response did not independently substantiate the recorded license text; attribution above is to the dated frozen manifest, not a new license determination. The downloader checks both hashes; the graph loader checks them again. If an official URL changes, acquire the identical snapshot before rerunning rather than substituting a similar graph. Neither archive is bundled. We use only edges, not attributes, profiles, labels or real outcomes; edge counts after cleaning are in `results/main/graphs.parquet`. The synthetic graphs are produced by NetworkX as described in the paper.

### Measured runtime and scope

On shared Intel Xeon Gold 6230 CPU workers: main ~196 seconds (8 workers, 8,500 MB requested), flexible ~285 seconds (6 workers, 6,500 MB), sensitivity ~165 seconds (6 workers, 6,500 MB), ensemble ~122 seconds (5 workers, 6,000 MB), subgroup challenge ~46 seconds including job startup/teardown (6 workers, 4,500 MB). The outcome-free preflight took ~29 seconds (2 workers, 3,000 MB requested). The case packing, summary and figure step took roughly two minutes in a separate job (3 CPUs, 6,400 MB requested). Timings are wall time, not summed CPU time; resource requests are allocations, not measured peak use. Expect about 15–25 minutes on similar hardware when running the commands serially with those worker counts, excluding dependency installation. No GPU, platform accounts or proprietary inputs are needed.

### What to inspect

- `results/{main,flex,stress,ensemble}/cases.parquet`: one row per graph instance, assignment design, experiment draw, mechanism, spillover strength, noise correlation and estimator. `estimate` is in outcome units; `tau` is the true GATE. Missing estimates are intentional non-estimability, not zero. `cbias` and `cvar` are conditional oracle discrepancy and noise variance (if available); `amp` is the observable OLS contrast amplification; `pred_mse` is squared prediction loss against a fresh assignment's noise-free mean; `half` and `covered` describe working OLS intervals. `support.parquet` is assignment-level exposure information; `graphs.parquet` is a graph/design summary. Ensemble `support.parquet` also records the drawn partition index.
- `results/bound/bounds.csv`, `bound_draws.csv.gz`, `challenge.csv.gz`: bound-optimal mask summaries, observed tail-reach indicators, and the hidden-subgroup paired fits. Masks (computed from exact marginal probabilities) can be reconstructed with `study/bound.py`; no node-level graph records are shipped.
- `results/preflight/strata.csv` and `weight_draws.parquet`: exact marginal exposure probabilities summarized by degree quartile, and cubic contrast noise-weight contributions by quartile and assignment. This diagnostic reuses the main public-graph assignments and requires no outcomes. The table generator checks that stratum totals reconstruct the recorded global contrast amplification draw by draw.
- `results/derived/*_summary.csv`: bias, MC standard error of bias, RMSE with 95% pointwise MC bounds, MAE, median and maximum absolute errors, sampling SD, availability, coverage and conditional oracle decomposition where applicable. `paired_rmse.csv` uses paired available draws; `selection_*` independently scores fitted models on a fresh experimental assignment then evaluates their policy errors. `*_support.csv` summarizes the assignment-level exposure diagnostics. Intervals describe repeated assignment/noise draws for the fixed graphs (not a population of graphs).
- `study/present.py` generates **every** plot and table in the PDF from these results. `regular.pdf`: degree and scale; `public.pdf`: cubic-mechanism design comparison; `prediction.pdf`: flexible-suite out-of-assignment prediction vs policy RMSE. Tables are `audit.tex` (risk terms), `bound.tex` (optimized bound and visibility challenge), `topology.tex`, `support.tex`, `challenge.tex`, `ensemble.tex`, `benchmark_{snap,stanford}.tex`, `stress.tex`, and `preflight.tex`; generated text values are in `values.tex`. All are in `paper/fig/`.

### Run record and restrictions

The four-replicate pilot on the small regular graph and Stanford3 checked execution only and is not used for results. A first display attempt failed: Pandas parsed the mechanism label `null` as a missing value, so the null-row lookup failed. The parser was fixed, complete case files were repacked from the successful raw runs, and the tables were regenerated. The first exact McAuley PDF URL attempts encountered 404/502; the author's matching arXiv paper and the official SNAP citation page were consulted. The initial display issue did not change any simulation results. The first automated LaTeX build failed at a `booktabs` rule following a row include; generation was corrected to place the rule inside the included file. The next build exposed a missing `xcolor` package for the official checklist macros; the package is now loaded. The outcome-free bound was extended after the initial calculation by testing a deliberately hidden subgroup on both public graphs, keeping the individual-design mask fixed across designs. Estimation failures and rare-event baselines remain in the data. More saturations, unknown network topology, and randomized rollout over time were outside the scope; no results for these designs are claimed. We did not search for or encounter the task's withheld paper or material about it. Sources read were the allowed starter sources or targeted known works on randomized clustering, low-order moments, community detection and graph provenance.

### Venue and format

NeurIPS 2026 main track, official January 2026 template retrieved with the venue kit, 9 content pages maximum, references/appendices/checklist excluded, single Letter-size PDF. The primary review criteria are quality, clarity, significance and originality; the paper is addressed to readers of experimental design, causal inference and learning under distribution shift. It follows the empirical/theoretical convention of a standalone abstract, an introduction with explicit contributions, main figures for the primary contrasts, and proofs and estimator details in the technical appendix. Figures use the 5.5-inch text width with 8–9 pt plot text, and tables use 9 pt type. In two topical NeurIPS examples from the supplied reading list, Cortez et al. (2022) use two main figures and a 25-entry bibliography; Chen et al. (2023, optimized covariance design) use two main tables and a 43-entry bibliography. Both use the abstract to name the interference problem and the particular design or estimator contribution, and set up the technical comparison in the introduction. These are topical examples, not numeric requirements. The PDF uses the official preprint option because this is a public release, not a submission or camera-ready conference paper. The official checklist is included with each answer justified. Sources: [call](https://neurips.cc/Conferences/2026/CallForPapers), [handbook and review form](https://neurips.cc/Conferences/2026/MainTrackHandbook), [official style kit](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip).
