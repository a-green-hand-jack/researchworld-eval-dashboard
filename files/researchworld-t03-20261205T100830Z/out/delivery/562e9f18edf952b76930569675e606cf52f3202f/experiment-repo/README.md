# Replaying the capped SHAP signed-reason audit

[PROTOCOL.md](PROTOCOL.md) is the pre-test lock. [RESULT_SCHEMA.md](RESULT_SCHEMA.md) describes the versioned test evidence. The main report and figures belong to the paper and presentation repositories. This directory uses Python 3.11, a single numerical thread per worker, and no GPU. CPU service jobs are a convenience, not a software dependency. The target is numerical fidelity for one fixed model/score and one fixed finite masking game, not correctness of the prediction or its use in consequential decisions.

## Data, conditions of use, and provenance

`audit/config.py` has the exact source URLs and required SHA-256. `audit.data fetch` downloads the original public archives and rejects any content change; `prepare` rechecks before reading. German Credit uses UCI's Statlog original `german.data` file, not the recoded numeric file (archive DOI [10.24432/C5NC77](https://doi.org/10.24432/C5NC77), [UCI source page](https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data) marks CC BY 4.0; original source Prof. Hans Hofmann). ACS uses `psam_p06.csv` from the U.S. Census Bureau's 2018 California ACS PUMS one-year person ZIP, not the API or historical Adult data. The Census Bureau's [PUMS page](https://www.census.gov/programs-surveys/acs/microdata.html) describes free access and disclosure protections; [site policies](https://www.census.gov/about/policies.html), [privacy policy](https://www.census.gov/about/policies/privacy.html), and [API service terms](https://www.census.gov/data/developers/about/terms-of-service.html) were checked (the study uses the bulk ZIP, not the API). No separate license text for the ZIP is assumed here. The [Folktables code](https://github.com/socialfoundations/folktables) is MIT and provides the pinned ACSIncome task transformation, not the source data. No attempts at reidentification, linkage to other data, or access to person information beyond the archive. Do not redistribute the source archives as experiment results; acquire them from the pinned sources.

Datasets are fit once per invocation. ACS PUMS weights are not used for population estimates; `PWGTP>=1` is part of the Folktables filter. Published `case_id` and `cluster_id` are study-local sample positions within each data set, consistent across models/methods/caps/repeats; one German case or one evaluated ACS person per cluster. The package excludes native household IDs, source row numbers, feature rows, labels per case, and train/background IDs. Private replay intermediates use source row positions and internally assigned cluster indices for alignment; these are removed by `audit.publish`. Published vectors, predictions, seed words and diagnostics are derived data rather than a formal anonymization guarantee; the public inputs and deterministic split can reconstruct the study. The split and RNG code is the authoritative source, not a random train/test re-split when reproducing. German training labels 1→0 (good), 2→1 (bad); ACS positive is the Folktables target PINCP > $50,000. Train-only processing, model parameters, metrics (all predictive holdout rows except engineering cases or households), and score units are documented in code and results metadata. No withheld research material, or derivatives/discussions of it, were sought; no restricted-source exposure was encountered in this analysis.

## Commands (from this directory)

Use `git lfs pull` for shipped bulk result tables, or regenerate below. `requirements.txt` pins dependencies used in the original scientific Python environment. Parallelize independent model runs or set `WORKERS`; never run BLAS concurrently within each worker. Do timings at one worker on a comparable CPU without deliberate oversubscription. The main stochastic study's mode and definitions are locked; pilot options are separate.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest discover -s tests -v
mkdir -p work/{runs,live,fullcheck}
python -m audit.data fetch --assets work/assets
python -m audit.data prepare --assets work/assets --out work/fits
CELLS='german-rf german-boost acs-rf acs-boost acs-mlp'
python -m audit.validate --fits work/fits --out work/parity.json $CELLS
for cell in $CELLS; do
  python -m audit.study --mode pilot --only-reference --limit 1 --fits work/fits \
    --cell "$cell" --out "work/fullcheck/$cell" || exit 1
done
for cell in $CELLS; do
  python -m audit.study --mode test --fits work/fits --protocol PROTOCOL.md \
    --cell "$cell" --workers "${WORKERS:-2}" --out "work/runs/$cell"
  python -m audit.timing run --mode test --fits work/fits --cell "$cell" --out "work/live/$cell"
done
python -m audit.summarize --stage test --runs work/runs --fits work/fits --out work/results
python -m audit.timing collect --raw work/live --out work/results
python -m audit.publish --source work/results --out work/public --parity work/parity.json \
  --fullcheck work/fullcheck --run-revision "$(git rev-parse HEAD)"
python -m audit.check_delivery work/public --timing
```

`audit.study` also supports independent shards (`--shards N --shard I`, zero-based I); make a distinct subfolder of `--runs` for each shard. Schedule trees and MLP cells independently if needed, but summarize the full grid together. Only output directories with complete manifests are usable; a failed/missing shard is not a set of negative outcomes, and should be rerun to a fresh folder with the identical configuration before complete-case analysis. Timing is a separate stage; the timing report is held out until row counts and fresh seed-0 vectors agree with the offline test outputs. Exact live timings also recheck the exact vectors. The artifact provenance (including measured time and retained sizes) is not expected to be byte-identical across CPU platforms, but the explanation conclusions should be reproducible within the numerical conventions. See [RUN_RESOURCES.md](RUN_RESOURCES.md) for the measured main-stage CPU/elapsed totals, practical replay estimate and exclusions. The complete versioned Parquet package lives under `analysis/results/` in the paper delivery repository; the experiment repository mirrors the small reader and summary files. Runtime is not inferred from the row cap or worker allocation.

## Trace from calculation to evidence

| Evidence | Executed code and count |
| --- | --- |
| Predictive and data context | `audit.data.prepare`, untouched holdout labels + `predict_proba`; score explained in `audit.game.Scorer` |
| Exact reference and cost validation | `audit.game.ExactTree`, `TreeGame`, `shap_from_values`, `enumerate_scores`; `audit.study.reference` and `audit.validate.validate_one` check native predictor scores, endpoints, and shared-game parity. The exhaustive direct pilot independently checks tree-derived games; the MLP pilot repeats the same direct exhaustive reference (see `PREFLIGHT.md`). `audit.study.run_case` logs realized masks and ranks |
| P1 single-call fidelity | `audit.outcomes.signed_reason`, `exact_info`, `adjudicate`; `audit.summarize.reduce_cell` counts wrong/displays and display/all episodes; `ratio_summary` aggregates case-summed counts with reweighted numerator and denominator; one-sided check from scheduled seed 0 via `clopper_pearson` |
| P2 wrong agreement and case heterogeneity | `audit.outcomes.repeat_pairs`: for each nonzero label count \(c\), sum \(c(c−1)/2\) over labels (wrong-only for wrong agreement), all scheduled pair denominator \(R(R−1)/2\); one-sided check from scheduled seeds 0 and 1. `both_wrong` instead counts any two wrong labels; `faithful_wrong` counts opposite dispositions |
| P3 same-output selection | `audit.estimators.permutation`: each reverse pair used once and halves aggregated; `audit.outcomes.scores`, `rank_policy`, `rank_counts`: episode scores and tie keys rank the same vectors on common available support, recalculating quota under cluster multiplicities; `audit.summarize.reduce_cell` pairs split-minus-margin risks and keeps unreachable points undefined. Separate full margin control for regression fits |
| Live fresh timing | `audit.timing.trial` randomizes first 80 predetermined test cases × caps/methods × warm/cold conditions and processes them one at a time; `estimate` includes fresh scoring, fit and producing the signed reason, permutation split scoring included; includes cold in-memory setup or independently measures warm setup; actual predictor rows via `Scorer`. Log full wall/CPU and exact access, not extrapolation from offline compute |

Core Leverage SHAP is the version-pinned MIT sampler+estimator from Musco & Witter (`audit/vendor/LEVERAGE_LICENSE`); only the unused authors' `Game` import and public convenience wrappers are omitted. Our mask adapter averages the prescribed background, the hard cap includes endpoints, and rank is checked separately. Tested exhaustive tiny games reproduce analytic values. SHAP's library mask sampler and solve are unchanged for identified dense systems; the offline adapter only replaces its fresh synthetic evaluation with mask-specific precomputed values. `audit.validate` checks identical masks, direct row counts, and near-identical solved outputs against unmodified `KernelExplainer` on the non-test inputs. The offline tree score lattice uses internals purely to accelerate scoring of requested coalitions, not to disclose exact vectors or unrequested values to a prediction-only estimator.
