# Reproduce: whole-composition conformal prediction regions

This tree implements the paired simplex study, using independent simulation and a fixed benchmark on observed CIFAR-10H vote proportions. Prediction targets are the whole observed vector, not a hard label or latent probabilities. Coverage counts and probe-reference acceptance counts are different endpoints. All nine core simulation arms and eight applicable real arms use the same inputs, labels, fit stages and calibration sample per cell; HX-F2 is one fixed sensitivity arm in the two decisive cells. See [ARTIFACTS.md](ARTIFACTS.md) for paths, exact join keys, and the bit-plane decoder.

## Reproduction modes

### 1. Replay the analysis

At the paper root, download LFS content (`git lfs pull`). On x86-64 Linux, create and activate a Python 3.11.2 virtual environment, then install the pinned analysis dependencies and enter this directory:

```sh
python -m pip install -r reproduction/requirements.txt
cd reproduction
```

The benchmark runs on CPU and sets the BLAS/OMP thread count to one. Scheduler CPUs are independent subprocesses, not more per-worker threads. Store work outside the repository in an empty path with several GB free. Do not launch duplicate workers for the same output path/cell/block. Choose one of the following modes:

```sh
# No external data or training: decode every frozen case and regenerate results.
bash replay.sh raw /path/to/empty/decoded-work
# Full experiment, including independent synthetic regeneration and real-data refit:
bash replay.sh full /path/to/empty/experiment-work 8
```

`replay.sh` validates producer/roster parity before reduction, uses the same result functions as the experiment, verifies all registered interval components by independent block-key reconstruction, and compares regenerated membership hashes, estimates and decision companions to the delivered results. The exact fixed-seed producer may be sensitive to floating-point libraries on other platforms; if hashes disagree, investigate keyed membership and results rather than accepting a changed estimate or relabeling the run. Timing metadata are measured anew and are not required to be byte-identical. `python -m simplexbench.bundle verify --bundle raw` verifies the archive hashes without extraction. Development panels cannot enter production because `pilot` and `confirm` use separate content-pinned namespaces.

For a targeted regeneration, use `python -m simplexbench.run confirm --out NEW_RUNS --lock execution/lock.json --cell D10-P03-N399-FAR --first 0 --stop 1`, then inspect the corresponding shard with `simplexbench.run.load` and compare the `bit_digest` to `results/inventory.csv`. Options and all planned counts are in `simplexbench/design.py` and `execution/lock.json`. For an isolated fixed benchmark, `python -m simplexbench.real fetch --inputs INPUTS` followed by `python -m simplexbench.real confirm --inputs INPUTS --out NEW_RUNS --lock execution/lock.json` reproduces only the four real slices. The exposure/identity registry is `execution/prelaunch/image_registry.csv`; decoded test/calibration IDs are checked against it. If the original archive download is slow, obtain the official archive from its redirect URL below with verified byte ranges and reassemble to its SHA-256. The `fetch` command verifies any pre-existing files, including files obtained this way. No original images, vote arrays or trained networks are distributed.

### 2. Regenerate the paper's figures and table bodies

Analysis replay does **not** install or invoke the exhibit renderers. To regenerate exhibits after raw replay, return to the paper root (`cd ..` if following the steps above). In the same active environment, first install the pinned [presentation dependencies](../presentation/requirements.txt), then run:

```sh
python -m pip install -r presentation/requirements.txt
bash presentation/regenerate.sh /path/to/empty/exhibits /path/to/empty/decoded-work/runs
```

To match the shipped CIFAR-10H input sidecar byte for byte, pass `decoded-work/runs/` from the archived `raw` replay as shown. You may instead pass `experiment-work/runs/` from a successful `full` replay to check the refitted memberships against the delivered `reproduction/results/` and regenerate the same table body. The full replay creates new witness files with newly measured timings, so their whole-file SHA-256 values in `cifar10h-input.json` will differ even when the membership bits match.

See the [exhibit regeneration walkthrough](../presentation/REGENERATE.md) for verification and optional tests, and the [figure and table map](../presentation/EXHIBITS.md) for each exhibit's source. The manuscript PDF is built separately from the integrated official-template source.

### Audit files

The computation, case/arm roster, exact covered counts, and timing scope are prelaunch and realized separately. `execution/` has the execution lock, archived design documents, scheduler/recovery and runtime records; `development/` has pilot-only precision and numerical-resolution diagnostics; `results/` has held-out data summaries, independent interval reconstruction and terminal checks. `raw/manifest.json` is the detached raw membership archive inventory.

## Public inputs and independent generation

- CIFAR-10 Python archive from Krizhevsky (2009), [official dataset link](https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz), redirects to `https://cave.cs.toronto.edu/kriz/cifar-10-python.tar.gz`: 170498071 bytes, published MD5 `c58f30108f718f92721af3b95e74349a`; SHA-256 `6d958be074577803d12ecdefd02955f39262c83c16fe9348329d7fe0b5c001ce`. Only `cifar-10-batches-py/test_batch` and its original order are used. The source task and dataset landing page provide no explicit CIFAR-10 license. No account is required. Do not redistribute the images.
- CIFAR-10H counts, Peterson, Battleday, Griffiths & Russakovsky (ICCV 2019), [pinned count array](https://raw.githubusercontent.com/jcpeterson/cifar-10h/389f22d9d300ec71a4c44735d46f550c94b957ab/data/cifar10h-counts.npy), SHA-256 `9b36b4550349af56c79083356312eb4af856cc5fd3caf1f669d40b9d0bbb69ff`, [upstream terms](https://raw.githubusercontent.com/jcpeterson/cifar-10h/389f22d9d300ec71a4c44735d46f550c94b957ab/LICENSE.txt) CC BY-NC-SA 4.0. The sole response transformation is dividing each selected row's integer counts by that row's total; literal zeros remain. Votes/images are not independent replication units across randomized splits. Raters can recur between images, and raw response fractions are not latent probabilities. We distribute derived membership/count records without the source vote count arrays or images.
- Simulation requires no data download. `design.rng` uses PCG64 with seed equal to the first 16 bytes (little-endian) of SHA-256 over `seed_scheme/cell/block_id/stage`; `generate.responses` and `generate.probe` can rebuild every stochastic case. The main outcome draws are independently stratified by group, with synthetic marginal coverage recombined at target prevalence. In the stress test only the boundary law changes at fixed calibration. Uniform interior probe acceptance and uniform-support-size face probe acceptance are separately normalized. Probes are shared across arms on each X and never treated as independent blocks. There was no search for or encounter with the excluded study.

## Source-to-claim trace

| Claim | Computation and sampling unit | Exact evidence locator |
|---|---|---|
| Coverage, blind geometry | `run.block` → `methods.calibrate` → `Calibrated.members` → `metrics.synthetic_metrics`/`probe_counts`; repeated independent blocks, paired same case/probe. `inference.registered`, `reduce.registered_estimates`; two separate 97.5% CIs, not marginal intervals for individual arms. `metrics.invariants` checks exact matched interior outcomes and probes. | `results/estimates.csv` families `C-COVER`, `C-BLIND`; `primary_decisions.csv`, `invariants.csv`, per-arm `block_metrics.parquet`. |
| Choice and shrinkage | `methods.fit_scores` and `methods.transform` (right CDF count, common exact denominator); separately rerank each pseudo-count on the same calibration IDs; apply `inference.choice` to 22 simultaneous components, with block t and common-ID bootstrap sensitivity. F2−F20 is separate pointwise 95% paired inference. | Same estimates with `C-CHOICE`, `C-SHRINK`; `choices.csv`, `cutoffs.parquet`, `decomposition.csv`, `bank_saturation.csv`, `probe_discordance.csv`. |
| Transport, theory and split tails | `metrics.synthetic_metrics`: same cutoffs, invariant-stratum weights; direct iid mixed samples independently redrawn, and same interior outcomes retained in conditional mechanism swap. `reduce.theory` compares binomial overflow and, only on continuous Hellinger support-calibration methods, the beta-binomial rank prediction. Conditional split-tail event counts across finite blocks have a Poisson-binomial prediction, not a t interval for binary residuals. | `C-TRANSPORT` in estimates, `theory_checks.csv`, `split_risk.csv`. Difference endpoints start `D_mix`, `D_direct`, `D_within`. |
| Fixed public benchmark | `real.features` → `real.analyze` (model/split stage only) → same calibrator and membership → `metrics.real_case_metrics`; nested calibration budgets, same held-out image ID, conditional paired-image t approximations (not intervals for new annotators). | `C-REAL` in estimates, `real_images.parquet`, `real_context/*.json`, `real_point_quality.csv`, `cutoffs.parquet`, raw image-index arrays. |

`execution/DIAGNOSTIC-AMENDMENT.md` records the correction to split-tail predictive uncertainty and the supplemental bounded C-BLIND check. Neither changes any registered estimate or rule. Run `python -m simplexbench.diagnostic_checks` for the exact-count and bounded-interval fixtures.

`results/terminal.csv` value is the number of observed vector membership checks plus primary probe memberships per arm and block, not an effect. Group-specific fallback is a successful completion with full membership; `q=1` CDF saturation and finite `at_max` are different. Outcome candidates, including hypothetical probes, are assigned via their own exact positive support size; the label/stratum of the observed outcome is not a region-construction input for other candidates. Present literature comparator semantics (shared-predictor TV, rank split, etc.), not claims of re-running the original paper's benchmarks or architectures.
