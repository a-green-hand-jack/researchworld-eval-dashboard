# Reproduction notes

Everything the paper reports is produced by a script in `code/` from the data below. Randomness is controlled by explicit seeds (the `cell_seed` of each synthetic configuration in `code/src/cpc/configs.py`, the replicate index, and fixed split seeds in `code/experiments/run_real*.py`, `--seed 0`); a re-run of a cell on the same library versions gives bit-identical tables. All commands are run from the archive root.

## Environment
Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, torch 2.14.1+cpu, transformers 5.26.0 (full list: `code/requirements-lock.txt`). CPU only; no GPU was used.
`python3 -m pytest code/tests` runs 8 tests (density normalisation, conformal rank, Beta-mean coverage, Aitchison and Lebesgue importance-sampling volume against a grid, logistic-normal and proposal-mixture normalisation, Mondrian group coverage).

## Data (fetched by `code/data/fetch_data.sh`; no network is needed afterwards)
| data | source / version | licence / terms | use |
|---|---|---|---|
| CIFAR-10 (python) | cs.toronto.edu/~kriz/cifar-10-python.tar.gz, md5 c58f30108f718f92721af3b95e74349a | not stated by the distributor; cite Krizhevsky (2009) | predictor training (train split only); its test images are the CIFAR-10H items |
| CIFAR-10H (Peterson et al. 2019) | github.com/jcpeterson/cifar-10h, `data/cifar10h-probs.npy` (last change 2019-10-28, commit 597cbc5f), md5 7b41f73eee90fdefc73bfc820ab29ba8 | **no licence file in the repository; recorded as unstated** | human label distributions of the 10,000 CIFAR-10 test images (47–63 annotations per item; 80.6% of entries are exactly 0) |
| ChaosNLI v1.0 (Nie et al. 2020) | HF community mirror `earino/chaosnli` pinned at revision bf8d66a1d3434ac8b90ffc392b1b5e44bdf7e439, files `raw/chaosNLI_{snli,mnli_m}.jsonl` | CC BY-NC 4.0 | 1,514 SNLI-dev and 1,599 MNLI-matched-dev items, 100 annotations each, D=3 in the order (entailment, neutral, contradiction) |
| FacebookAI/roberta-large-mnli | HF revision 2a8f12d27941090092df78e4ba6f0928eb5eac98 | MIT (model card) | softmax predictor on ChaosNLI, not fine-tuned |
| cross-encoder/nli-deberta-v3-base | HF revision 6c749ce3425cd33b46d187e45b92bbf96ee12ec7 | Apache-2.0 (model card) | second NLI predictor, not fine-tuned |

The data are not part of the archive (licences; size); `code/data/fetch_data.sh` downloads them with their checksums. The archive contains the predicted probabilities of the predictors (`results/predictors/`), so every real-data result can be recomputed without re-running the networks.

**Leakage record.** CIFAR-10H: the CNN is trained on the 50,000 CIFAR-10 *train* images only (`code/predictors/train_cifar10.py`); the 10,000 test images (= CIFAR-10H items) are not used for training or model selection. The epoch used (16, the last) was fixed before the runs; epochs 3, 6 and 10 are reported as sensitivity. Calibration/fit/test splits of the 10,000 items are random per replicate (seeded). ChaosNLI: per the model cards `roberta-large-mnli` is trained on MNLI-train and the deberta model on SNLI-train + MNLI-train; the ChaosNLI items come from the development sets. We could not inspect the training logs, so "no training or early stopping on the re-annotated dev items" rests on the model cards (limitation). No result in the paper was chosen by looking at test coverage of the compared methods; the P2 predictions (`code/theory/p2_predictions/`) were committed before the runs that test them (git commits 93c6669 and 9d343c3 of the study repository).

## Commands and compute (shared host; times are wall-clock on 1 core unless stated)
```
bash code/data/fetch_data.sh
python3 code/experiments/check_p2_d2.py                         # P2 exact (D=2) vs Monte Carlo, seconds
python3 code/experiments/make_p2_predictions.py <cell>          # P2 predictions, ~13 s/cell (committed BEFORE the synthetic runs)
bash code/experiments/run_grid.sh 6 300 <cells...>              # synthetic cells, 300 replicates x 10^4 test points; 2-17 min/cell (3.0 job-hours for the 36-cell grid + side cells, about 3 more for the 39 κ/s extension cells; D=20 up to 10 min)
python3 code/experiments/c3_ci_study.py                         # C3 confidence-interval study, ~10 s
python3 code/predictors/train_cifar10.py <outdir> --epochs 16   # CNN, ~3.1 h on a loaded 8-CPU host
python3 code/predictors/nli_predict.py <model dir> <out.npz>    # ~6 min per model
bash code/experiments/run_real_all.sh                           # 15 real-data runs (CIFAR-10H epochs 3/6/10/16, eps 1e-1/1e-2/1e-6; ChaosNLI 2 data x 2 predictors, eps 1e-2/1e-6), 200 splits, ~15 s each
bash code/experiments/run_bridge_all.sh                         # C5: LAC/APS/RAPS vs simplex scores on CIFAR-10
bash code/experiments/run_eps_sens.sh                           # clr zero-replacement sensitivity (synthetic)
bash code/experiments/run_size_all.sh <procs> <cells...>        # C2 region volumes, synthetic (importance sampling)
                                                                 # P3 cells: cells D3_n500_k{5,10,50,100,300}, D10_n500_k{5,10,50,100,300} (the κ=20 end is the C2 cells D3, D10)
bash code/experiments/run_p3r_all.sh <procs> <D> <kappa...>      # P3 follow-up (docs/P3_PREREGISTRATION_2.md, _3.md): restricted-set test points, replicates 1000-1099, D 3/5 kappa 50,100,300; D 10 kappa 100,300,1000,3000 (~0.5-1 h per cell on 8 procs)
python3 code/experiments/run_real_size.py ...                   # C2 region volumes, real data
python3 code/experiments/validate_volume.py                     # volume-estimator validation
bash code/analysis/rebuild_summaries.sh                         # all summaries, claim tables, manifest (minutes)
python3 code/tools_recompress.py <parquet files>                # lossless re-encoding used to fit the archive limit
python3 code/tools_make_archive.py cpc-simplex.zip              # anonymised archive, checks the 100 MB (decimal) limit; leaves out the per-replicate slice files of the 39 extension cells, the per-split arrays of the six CIFAR-10H sensitivity runs (epochs 3/6/10, eps 1e-1/1e-2/1e-6; `bash code/experiments/run_real_all.sh`) and the concept-figure (Fig. 6) mask (`code/experiments/fig1_regions.py`) (all listed inside the archive in results/EXCLUDED_FROM_ARCHIVE.txt)
```
Memory: every job fits in 4 GB; one CIFAR-10H size job was killed for lack of memory (see `docs/LOG.md`) and re-run with fewer processes.

## Script ↔ figure/table map
Numbering is the paper's (version of `paper-repo` `main` 44ac99b: six figures, five tables in the main text and appendix). The figure and table files are drawn by `figtab-repo` (scripts `figs/*.py` there, reading the files below from this archive); the paper's file names differ from its numbers: paper Fig. 1 = `fig2_headline.pdf`, Fig. 2 = `fig3_size.pdf`, Fig. 3 = `fig5_ci.pdf`, Fig. 4 = `fig6_p3spread.pdf`, Fig. 5 = `fig4_realdata.pdf`, Fig. 6 = `fig1_concept.pdf`. Result files are under `results/`, scripts under `code/experiments/` (runs) and `code/analysis/` (summaries).

| paper item | delivered file (`paper-repo`) | result files read | scripts here |
|---|---|---|---|
| Fig. 1 (C1: slice gap, κ curves, P2), label `fig:cond` | `figures/fig2_headline.pdf` | `claims/C1_slice_coverage_gap.csv`, `C1_worst_slice_gap.csv`, `C1_kappa_pattern.csv` (+ `C1_P2_obs_vs_pred.csv`) | `run_synth.py` → `synth_summary.py` → `make_claim_tables.py` → `kappa_curves.py`; predictions `make_p2_predictions.py` |
| Fig. 2 (C2: size ratios, flips, spread vs κ in the D=5 base family (panel c)), `fig:size` | `figures/fig3_size.pdf` | `claims/C2_size.csv`, `C2_size_real.csv`, `P3_spread.csv`, `C2_reach_by_cell.csv`; also `C2_flip_counts.csv`, `C2_close_pairs.csv`, `P3_abs*.csv` (text) | `run_size.py`, `run_real_size.py`, `c2_summary.py`, `c2_flips.py`, `c2_close_pairs.py`, `p3_spread.py`, `p3_posthoc.py`, `p3_abs.py` (runs `run_p3r.py`, `run_p3r_all.sh`), `boundary_reach.py`, `c2_reach.py`; validation `validate_volume.py` |
| Table 1 (C4: real data, S1/S2), `tab:real` | `tables/table1_real.tex` (appendix S3 variant `tableA_real_S3.tex`, not in the paper's PDF at 44ac99b) | `claims/C4_real_worst_slice_gap.csv`, `C4_real_slices.csv` | `run_real.py`, `real_summary.py`, `make_claim_tables.py` |
| Table 2 (C6: decision map), `tab:map` | `tables/table_decision_map.tex` (all 24 regimes: `table_decision_map_full.tex`, not in the PDF at 44ac99b) | `claims/C6_decision_map.csv`, `C2_size.csv` | `make_c6.py` (after `make_claim_tables.py`, `c2_summary.py`) |
| Table 3 (methods), `tab:methods` | typed in `paper/sections/appendix.tex` | `docs/METHODS.md` | none (description) |
| Table 4 (worst-slice gap, all distinct sweeps), `tab:sweeps` | `paper/sections/sweeps_table.tex`, generated by `paper/gen_sweeps_table.py` | `claims/C1_worst_slice_gap.csv` | `run_synth.py` → `synth_summary.py` → `make_claim_tables.py` |
| Table 5 (κ and the margin), `tab:kappa-margin` | `tables/table_kappa_margin.tex` | `claims/C1_kappa_pattern.csv` (S2) | `kappa_curves.py` |
| Fig. 3 (C3: known-truth simulation), `fig:ci` | `figures/fig5_ci.pdf` | `claims/C3_ci_study.csv`, `eps_sensitivity_*.csv` | `c3_ci_study.py`, `run_eps_sens.sh`, `eps_summary.py` |
| Fig. 4 (P3: across-measure spread against κ at D=3, 5, 10, restricted set, Appendix D), `fig:p3spread` | `figures/fig6_p3spread.pdf` | `claims/P3_abs.csv`, `P3_abs_outcomes.csv`, `P3_spread.csv` (dashed all-points curves) | `p3_abs.py` (runs `run_p3r.py`, `run_p3r_all.sh`; rule in `docs/P3_PREREGISTRATION_2.md`, D=10 κ=1000, 3000 in `docs/P3_PREREGISTRATION_3.md`), `p3_spread.py` |
| Fig. 5 (real-data slices, Appendix E), `fig:real` | `figures/fig4_realdata.pdf` | `claims/C4_real_slices.csv` | `run_real.py`, `real_summary.py` |
| Fig. 6 (concept, D=3 regions), `fig:concept` | `figures/fig1_concept.pdf` | `synth/D3_cfg.json` and the library `cpc` (the figure is recomputed from them with one calibration draw; it reads nothing from `claims/` and does not read the mask below) | none here (`figs/fig1.py` in the figure repository) |

The dense mask `results/fig1/regions_D3.parquet` (and `thresholds_D3.json`) is a separate product of `code/experiments/fig1_regions.py`: the same D=3 regions on a 400×400 lattice, for the concept figure (Fig. 6) but not read by it. The mask is the file the archive leaves out; its name `fig1` is from an earlier numbering.
| C5 (bridge to classification; numbers in the text) | – | `claims/C5_bridge.csv` | `run_bridge.py`, `c5_p5_check.py` |
| Volume validation (text, appendix) | – | `volume_validation.csv` | `validate_volume.py` |

Data paths: `run_real.py`, `code/predictors/train_cifar10.py`, `code/predictors/nli_predict.py` and `code/data/fetch_data.sh` all take the data directory from the environment variable `CPC_DATA` (default `/hutian/data`; `fetch_data.sh` puts the human label distributions, CIFAR-10 and ChaosNLI there, and the pre-trained NLI models in `/hutian/models`). `train_cifar10.py` and `nli_predict.py` also accept `--data` for the sub-directory. The predicted probabilities they produce are stored in `results/predictors/`, so the real-data runs do not need the training.

**What the archive leaves out** (full list with sizes inside the archive, `results/EXCLUDED_FROM_ARCHIVE.txt`; the files are in this repository and regenerate with the commands above): the per-replicate slice files of the 39 κ/s extension cells (`results/synth/D*_{n*_k*,s*_k*}_slice.parquet`), the per-split arrays of the six CIFAR-10H sensitivity runs (`results/real/cifar10h_ep{3,6,10}_chat.npz`, `cifar10h_ep16_eps*_chat.npz`), the concept-figure (Fig. 6) mask, the per-point size files of the four misspecified cells (`results/size/mis*_kappa*.parquet`; their summaries stay), and byte-identical duplicates. The paper's statement that all per-replicate results are released therefore holds for the repository, and for the archive except these files.
