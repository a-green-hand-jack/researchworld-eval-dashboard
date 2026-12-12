# Freeze (written before any confirmation cube was summarised)

Code revision at freeze: `ef494a6c7e446bf40e85a9b69501a625082d648d`. Development benchmarks: gpqa, gsm, ifeval, musr.
Everything else in the study (all designs x estimators x budgets) is run for every benchmark; the choices below only select which
rows enter the confirmatory contrasts, and they are made from the development benchmarks alone.

## Selection rule (fixed in `docs/DESIGN.md` before the dev run)
Score of a method = mean over regimes (random, extrapolation, similarity), primary budgets n/N in {2,5,10}% and development benchmarks
of the log ratio MAE(method)/MAE(n random items, plain mean); lower is better. Regimes in the score: random, extrapolation,
similarity-held-out (the name-based family rule is a 4-benchmark check and is not used for selection). Ties within 0.005 are resolved by the order of the sorted table (no further rule).
- **ours** = best member of the lambda family (designs random/strat/latent/uneq x estimators irt0 (lambda=0), pirt (n/N), diff_cf (1),
  irt_lamhat (lambda chosen on sources)): `latent/pirt`.
- **best published baseline** = best of the four re-implementations (anchor/mean = Anchor Points, anchor/pirt = tinyBenchmarks-style,
  info/irt0 = metabench-style, random/ridge = assessor-style): `anchor/pirt`; chosen once, globally.

Scores (log MAE ratio, mean over regimes/budgets/dev benchmarks):
method
latent/pirt         -0.452
strat/pirt          -0.448
random/pirt         -0.438
uneq/pirt           -0.437
latent/irt0         -0.434
latent/irt_lamhat   -0.432
strat/irt0          -0.432
strat/irt_lamhat    -0.423
random/irt0         -0.421
uneq/irt0           -0.419
uneq/irt_lamhat     -0.417
random/irt_lamhat   -0.412
uneq/diff_cf        -0.140
random/diff_cf      -0.132
strat/diff_cf       -0.130
latent/diff_cf      -0.124

method
anchor/pirt    -0.428
info/irt0      -0.353
random/ridge   -0.330
anchor/mean     0.053

By regime, all methods (primary budgets):
regime              extrapolation  random  similarity  score
method                                                      
anchor/irt_lamhat          -0.382  -0.600      -0.381 -0.454
latent/pirt                -0.303  -0.612      -0.441 -0.452
strat/pirt                 -0.312  -0.611      -0.422 -0.448
random/pirt                -0.279  -0.608      -0.427 -0.438
uneq/pirt                  -0.282  -0.614      -0.416 -0.437
latent/irt0                -0.283  -0.599      -0.421 -0.434
latent/irt_lamhat          -0.251  -0.598      -0.448 -0.432
strat/irt0                 -0.293  -0.599      -0.403 -0.432
anchor/pirt                -0.294  -0.608      -0.381 -0.428
strat/irt_lamhat           -0.245  -0.598      -0.424 -0.423
random/irt0                -0.259  -0.595      -0.410 -0.421
uneq/irt0                  -0.261  -0.600      -0.396 -0.419
uneq/irt_lamhat            -0.228  -0.604      -0.419 -0.417
anchor/irt0                -0.283  -0.595      -0.370 -0.416
random/irt_lamhat          -0.205  -0.595      -0.436 -0.412
anchor/ridge                0.019  -0.725      -0.492 -0.399
latent/lam25_cf            -0.171  -0.542      -0.411 -0.375
strat/lam25_cf             -0.175  -0.539      -0.396 -0.370
latent/lam25_naive         -0.134  -0.553      -0.417 -0.368
info/pirt                  -0.180  -0.596      -0.316 -0.364
strat/lam25_naive          -0.137  -0.549      -0.402 -0.363
latent/lam50_naive         -0.256  -0.468      -0.355 -0.360
uneq/lam25_cf              -0.133  -0.555      -0.391 -0.359
random/lam25_cf            -0.126  -0.544      -0.400 -0.357
strat/lam50_naive          -0.265  -0.465      -0.338 -0.356

## Other frozen rules
- Contrast (iii): pairs of targets in the same split with true gap > 1.0 x sqrt(2) x SE_SRS(n at 5% of N); p = mean source accuracy.
- Pooling: DerSimonian-Laird random effects over benchmarks of the per-benchmark log MAE ratio; within-benchmark variance from the
  bootstrap over target families x subset draws; one-sided upper 95% bound = estimate + 1.645 SE.
- A pooled cell is `inconclusive` when its effective independent targets (sum over benchmarks of target families) < 60 or fewer than 4 benchmarks.
- Draws: random/strat/latent/uneq 10 per split (40 in the extrapolation split), anchor 3, info 1.
- Similarity-held-out rule: kappa-quantile q = 0.97, largest group <= 0.15 of the models, average linkage on 1 - kappa, 5 balanced folds; fixed in `fewitems/data.py` at this revision.
- Internal sanity check of the re-implemented published methods: `results/sanity_published.csv` (random regime, n = 100, development benchmarks).

## Addendum (written after the confirmation cubes were produced, before any confirmation summary was looked at)
- The selection of `ours` / `published` above is unchanged. The between-benchmark interval was changed from the normal DerSimonian-Laird
  interval to the Hartung-Knapp interval (t quantile with k-1 degrees of freedom, variance floored at the DL variance), because the number of
  benchmarks is small (9 confirmation, 13 in all). The frozen DL normal intervals are still written (`se_dl`, `lo_dl`, `hi_dl`,
  `hi_one_sided95_dl`) so both can be compared; `lo`, `hi`, `hi_one_sided95` are Hartung-Knapp. The interval is wider or equal, never narrower.
- Code moved from `fewitems/`, `scripts/` to `code/fewitems/`, `code/scripts/` (delivered path); the engine files (`run.py`, `estimators.py`,
  `designs.py`, `irt.py`, `data.py`, `cells.py`) are byte-identical to the frozen revision, so development and confirmation cubes come from the same engine.

## Addendum 2 (written when the last cubes were completed; no selection depends on it)
- Correction of the sentence above: `estimators.py` is **not** byte-identical to the frozen revision any more. Commit `0588d87` adds a guard in the
  ridge estimator for a zero-variance queried item (a singular solve occurred with 10 sources in the source-count ablation, and in the main cube of
  one benchmark). The guard only changes the code path that previously raised `LinAlgError`; where the unguarded code ran to completion the
  result is the same. The raw cubes carry the revision that produced them: the four development benchmarks `ef494a6` (before the move to `code/`), the other eight
  OpenLLM/HELM confirmation benchmarks `976a0d3` (move to `code/`; engine files byte-identical to `ef494a6`) and `mmlu_pro` `0588d87` (with the guard;
  its first run failed with the singular solve). The source-count ablation cubes that failed were re-run at `0588d87`. Re-running an
  existing split with the guard reproduces the stored numbers up to float32 round-off (checked on re-run ablation cubes).
- Similarity rule report (`idea-repo`#5, accepted): `results/sources_left.csv` gives, per benchmark and fold, the number of sources before and after
  pruning and the share left. The frozen rule (q = 0.97, cap 0.15) is kept in every case; exactly one fold has fewer than half of the sources left
  (bbh, fold S3, 49.7%), flagged in the file by `fewer_than_half_left`. The random-removal arm is descriptive only.
- The source-count ablation (10/30/100/all sources) covers the random design only; `sources_setting` gives the setting (`all` for the main cubes).
- Added after the main analysis, labelled exploratory (not part of the frozen contrasts): `results/contrast_vs_reference.csv`
  (`code/scripts/contrast_vs_reference.py`), paired log MAE ratios of ours/published/stratified/naive-residual vs other references on the same targets.
