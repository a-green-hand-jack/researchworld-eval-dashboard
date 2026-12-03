# Code and reproduction notes

Evaluation of conformal regions for compositional outputs (oracle-referenced regret, coverage law, strata, rank
reversals under reference measures, zero replacement, Track C label sets). Everything in `results/` is produced by
the scripts below; nothing is typed in by hand.

## Layout
```
code/src/comp/      library: geometry.py (ILR/CLR/ALR, Jacobians), dgp.py (synthetic cells with known P(y|x)),
                    models.py (mean, dispersion, Dirichlet and logistic-normal working models), scores.py (all scores),
                    volumes.py (Lebesgue / Aitchison volumes: radial MC, multiple importance sampling),
                    conformal.py, synth.py (synthetic protocol), real.py (CIFAR-10H), trackc.py (label sets)
code/scripts/       run_synth.py, run_real.py, run_text.py, run_trackc.py, prep_cifar.py, prep_topics.py,
                    aggregate.py, aggregate_real.py, aggregate_sweeps.py, checks.py, check_fig1.py (tidy tables and checks)
code/tests/         numeric checks P1-P6 (pytest)
code/package_anonymous.sh   builds the anonymous code ZIP (code/ + results/, no data, no git metadata)
results/            raw per-run CSVs (synth/, band/, real/, trackc/) and tidy tables (tidy/); see results/README.md
```

## Environment (versions used)
Python 3.11.2; numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1, pandas 3.0.6, torch 2.14.1 (CPU; only `prep_cifar.py`),
pytest. No GPU. Set `COMP_DATA` to the directory holding the data files (default `./data`).

## Data (the only external data are CIFAR-10 and CIFAR-10H; no account needed)
* CIFAR-10 python version, `cifar-10-python.tar.gz` (170 498 071 bytes, md5 c58f30108f718f92721af3b95e74349a) from
  https://www.cs.toronto.edu/~kriz/cifar.html (no licence stated; cite Krizhevsky 2009).
* CIFAR-10H human label distributions (`cifar10h-probs.npy`, 10 000 x 10, counts of about 50 annotators per image of
  the CIFAR-10 test set; Peterson et al. 2019, https://github.com/jcpeterson/cifar-10h, licence file of that repository: CC BY-NC-SA 4.0,
  non-commercial use with attribution and share-alike; checked 2026-12-01; file `cifar10h-probs.npy` md5 7b41f73eee90fdefc73bfc820ab29ba8, labels collected by Peterson et al., ICCV 2019).
* 20 Newsgroups (`sklearn.datasets.fetch_20newsgroups(subset="all")`, headers/footers/quotes removed; no licence file, collection
  of Lang 1995, `20news-bydate` version, https://ndownloader.figshare.com/files/5975967, archive sha256 8f1b2514ca22a5ade8fbb9cfa5727df95fa587f4c87b786e15c759fa66d95610 as verified by scikit-learn 1.9.1 on download, sklearn's cached pickle `20news-bydate_py3.pkz` sha256 afc3a99917af6144abfce837f8a42116c66c2df7efcabf697ed7e99dd1781ebc; 18 846 posts, 20 classes; the data are public Usenet posts, redistribution terms are those of the original collection, which we do not redistribute) as a second, interior-mass composition set: posts with >= 120 tokens; 30 % form an
  LDA corpus (K = 5, 10; document-topic prior 1), the remaining 4769 posts are the regression set, x = 100-d truncated SVD of the
  tf-idf of the first half of a post, y = LDA topic proportions of its second half (`prep_topics.py`, protocol in its docstring).
* Pretrained CIFAR-10 ResNet-20/32/44/56 (chenyaofo/pytorch-cifar-models, BSD-3-Clause; trained on the CIFAR-10
  training set only), loaded with `resnet.py` from the same repository. `prep_cifar.py` writes the softmax outputs on
  the CIFAR-10 test set (= the CIFAR-10H images) to `$COMP_DATA/c10_probs_<model>.npy`. Test accuracies 0.921 / 0.932 /
  0.9354 / 0.9425 (resnet44 / resnet56).

## Commands (from the directory holding `code/` and `results/`)
```
python code/scripts/prep_cifar.py                                  # ~3 min on 2 CPUs
python -m pytest -q code/tests                                     # P1 closed forms, P4, P5 exact LAC equivalence, volumes (~30 s)
# synthetic oracle study S: one call per (noise family in {dir,ln,lt,lmix,mult}, D in {3,5,10})
python code/scripts/run_synth.py --mode rep  --family ln --D 5 --reps 24          # -> results/synth/ln_D5.csv
python code/scripts/run_synth.py --mode band --family ln --D 5 --K 200            # -> results/band/ln_D5.csv  (C0, P4)
python code/scripts/run_synth.py --mode rep  --family ln --D 5 --methods extra --tag _x   # Dheur-style local ellipsoid
# real data R (CIFAR-10H) and Track C
python code/scripts/run_real.py --model resnet20 --reps 24 --n_cal 2000 --eps 1e-3
python code/scripts/run_trackc.py --reps 100
python code/scripts/prep_topics.py                                  # 20 Newsgroups (scikit-learn fetcher) -> LDA topic proportions, K=5,10
python code/scripts/run_text.py --K 5 --reps 24                     # -> results/real/topics_K5_*.csv
python code/scripts/run_synth.py --family mult --D 5 --eps 1e-5 --subdir epsweep --tag _eps1e-5      # synthetic zero-replacement sweep
python code/scripts/run_synth.py --family ln --D 5 --n_cal 2000 --regimes interior,boundary --hets 0.7 --subdir nsweep --tag _n2000   # n sweep
python code/scripts/aggregate.py && python code/scripts/aggregate_real.py && python code/scripts/aggregate_sweeps.py && python code/scripts/checks.py && python code/scripts/proximity_real.py && python code/scripts/aggregate_jav.py   # -> results/tidy/*.csv
python code/scripts/check_fig1.py                                   # Fig. 1 quadrature check -> results/tidy/check_fig1.json
```
Fix reruns: after the volume-estimator fix (see `results/tidy/README.md`, last section) the Dirichlet-HPD scores were recomputed with
`run_synth.py --methods dirL,dirL_h --subdir synth_fix` (and `--subdir nsweep_fix` for the n sweep); `aggregate.py:read_raw` merges them.
Seeds: synthetic replicate r uses data seed 1000+r and mean-function seed r mod 4; CIFAR-10H split seeds 2000+r;
Track C split seeds 3000+r. Every script is resumable and appends to its CSV.

Expected runtime (2-CPU sandbox on a shared, oversubscribed host, so wall-clock is pessimistic): synthetic D=3: ~25 s per
(cell, replicate); D=5: ~30-60 s; D=10: 2-10 min; real: ~3-5 min per split with volumes; Track C: ~10 min.
See `results/tidy/compute.csv` for the CPU hours actually used.

## Script behind each table / figure
| table / figure | tidy file | producer |
|---|---|---|
| coverage vs Beta band (C0, E1) | `coverage_synth.csv`, `coverage_band.csv`, `real_coverage.csv` | `aggregate.py`, `aggregate_real.py` |
| log-volume regret, contrast (i) | `volume_synth.csv`, `contrast_i_regret_synth.csv` | `aggregate.py` |
| worst-stratum gap, contrast (ii) | `strata_synth.csv`, `contrast_ii_gap_synth.csv` | `aggregate.py` |
| rank reversals (`trunc` rows = like-for-like with the real sets) | `rank_synth.csv`, `real_rank*.csv` (contrast iii) | `aggregate.py`, `aggregate_real.py` |
| zero replacement (C5) | `eps_sweep.csv`, `sweep_eps_synth.csv` | `aggregate_real.py`, `aggregate_sweeps.py` |
| n sweep | `sweep_n_synth.csv` | `aggregate_sweeps.py` |
| Track C (contrast iv) | `trackc_runs.csv`, `trackc_summary.csv` | `aggregate_real.py` |
| numeric checks, compute | `checks.csv`, `compute.csv` | `checks.py` |
| comparison with Javanmardi et al. | `javanmardi_*.csv` | `aggregate_jav.py` (runs: `run_synth.py --methods jav --subdir jav`, `run_real.py`/`run_text.py --methods jav --subdir jav`) |
| boundary proximity of the real sets (Fig. 4 axis) | `real_proximity.csv` (synthetic: `cells.csv`) | `proximity_real.py`, `aggregate.py` |
| Fig. 1 numbers | `check_fig1.json` | `check_fig1.py` |

## Statement about forbidden material
No page, paper or code concerning the withheld paper was searched for or read in producing this code.
