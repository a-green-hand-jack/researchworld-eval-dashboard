# Prior work and how the study relates to it (for `report`)

Every entry below was checked by title/authors/abstract (OpenAlex or arXiv API). Items marked [starter] come from the task's `starter_literature.md`. Nothing here has been read beyond the abstract unless stated; `report` should cite only what the text actually uses.

## Benchmark prediction from few items (the closest work)
- Anchor Points (Vivek et al., EACL 2024) [starter]: cluster items by source-model response vectors; estimate with cluster-weighted anchor scores. -> baseline `anchor` (correct-cluster weighting; prediction by weighted mean).
- tinyBenchmarks (Maia Polo et al., ICML 2024) [starter]: anchor items + IRT ability estimate; `p-IRT`, `gp-IRT` combine the observed mean with the IRT prediction. -> baselines `irt`, `p-IRT`, `gp-IRT`. Note p/gp-IRT already blend an empirical item mean with a model prediction, but with a fixed weight and without an unbiasedness guarantee or CI.
- metabench (Kipnis et al., ICLR 2025) [starter]: IRT-information item selection, GAM predictor. -> baseline `irt-info-select`.
- Pacchiardi et al. (arXiv 2409.03563) [starter]: assessor trained on the new model's answers on reference instances; features of instances. -> baseline `assessor` (we have no item text, so item features are source-model correctness profiles; state this departure).
- Active Evaluation Acquisition (Li et al., ICML 2025) [starter]: learned adaptive item selection. -> adaptive baseline; run only if budget allows, otherwise list as not run.
- Zhang, Dorner, Hardt (arXiv 2506.07673; NeurIPS 2025) [starter]: 11 methods over 19 benchmarks; supplies the data and the `benchpred` implementations. Used as the data source and for sanity-checking baselines; read their repo code, not any later work that discusses it (objective forbids it).
- Fluid Language Model Benchmarking (Hofmann et al., arXiv 2509.11106): IRT-based adaptive item selection. Related adaptive baseline.
- Balkir et al. (arXiv 2601.13885) [starter]: IRT adaptive testing for continuous scores; related, not a baseline (our scores are binary).
- ONEBench (Ghosh et al., arXiv 2412.06745) [starter]: sparse sample-level aggregation; related work only.
- Evaluation Examples are not Equally Informative (Rodriguez et al., ACL 2021): IRT leaderboard model; background for the latent-ability view.

## Statistical foundations we build on (what is new here is applying them to this setting)
- Survey sampling: Neyman 1934 (optimal allocation), Horvitz & Thompson 1952 (inverse-probability estimator), Cochran 1977 (Sampling Techniques), Sarndal, Swensson & Wretman 1992 (Model Assisted Survey Sampling: the difference/GREG estimator, whose unbiasedness does not depend on the working model).
- Prediction-powered inference (Angelopoulos et al., Science 2023) and cross-PPI (Zrnic & Candes, PNAS 2024): valid CIs with ML predictions as control variates.
- Active statistical inference (Zrnic & Candes, arXiv 2403.03208; ICML 2024): choose which points to label with probability driven by model uncertainty, unbiased estimator.
- AutoEval Done Right (Boyeau et al., arXiv 2403.07008, NeurIPS 2024): PPI for LLM evaluation with synthetic labels (the roles are different: there the predictor is a judge on the *same* model's outputs; here it is a model of *who answers what*, fitted on other models).

- PPI is the Difference Estimator (Mozer, arXiv 2603.19160, abstract read): PPI's estimators equal the survey-sampling difference estimator (Cassel, Sarndal, Wretman 1976). The estimator is therefore NOT claimed as new.
- Active Testing (Kossen et al., ICML 2021, arXiv 2103.05331) and Active Surrogate Estimators (Kossen et al., NeurIPS 2022): importance-sampled, unbiased risk estimation with surrogate models; the same design idea in another setting.
- Stratified Sampling for Model-Assisted Estimation with Surrogate Outcomes (Mozer, Pashley, Miratrix, arXiv 2602.12992): stratified design for model-assisted estimation.
- Efficient Benchmarking of AI Agents (Ndzomga, arXiv 2603.23749): task-subset selection preserving agent rankings under scaffold shift; related.
- Growing Pains (Habba et al., arXiv 2604.12843): multidimensional IRT with anchor items and fixed-parameter calibration for extensible benchmarking; related.
(All five: title/authors/abstract only; read before citing beyond positioning.)

## Positioning of the Tier 1 headline: source-difficulty-stratified selection with HT/difference estimation (added for idea-review-repo#5)
Headline as measured (paper-repo `results/primary.csv`): equal-size strata on the source models' mean item correctness, 2 items per stratum, HT mean (`strat|ht`) gives ~80% of random-subset RMSE, as much as `diff_src`, about as much as a fitted low-rank f-hat. Checked at title/abstract level only (search log, 2026-11-28 second pass); cite only to what `report` has read.

| Prior work | What it is close to | What it is not |
|---|---|---|
| Anchor points (Vivek et al.) [starter] | Uses source-model response vectors to choose items; clusters items. | Clusters on the full response vector, then weights anchors by cluster size and predicts by plug-in (no inverse-probability weights, no design-based guarantee); strata here come from a one-number summary (source mean) and the sample is randomised within strata. Our `anchor` baseline is the comparison. |
| tinyBenchmarks (Maia Polo et al.) [starter] | Stratified/clustered anchor selection and a blend of the observed mean with a model prediction (p/gp-IRT). | Anchors are a deterministic set; blend weight fixed; no probability design, so no unbiasedness or variance estimate under model shift. |
| metabench, SubLIME (Saranathan et al., ACL 2025), MINCE (Das et al., EMNLP Industry 2026) | Select items from source-model data for a compact benchmark; SubLIME learns a rank-correlation predictor, MINCE uses Monte Carlo over per-item logs of a few calibration models. | Deterministic selection, learned or simulated; none randomises within difficulty strata or gives an HT-type estimator. Not baselines unless budget allows; related work. |
| Yauney et al., How Reliable is LM Micro-Benchmarking? (arXiv 2510.08730) | Finds micro-benchmarks often do not rank models better than random subsets; the same difficulty as our ranking null. Supports the paired-floor reading. | A meta-evaluation, not an estimator. Its finding is background for our ranking result, not a competitor. |
| Survey sampling: stratification on an auxiliary variable, post-stratification, GREG/difference estimator (Cochran 1977; Sarndal et al. 1992; Breidt & Opsomer, Stat. Sci. 2017) | This IS the method class. `strat|ht` is stratified sampling on an auxiliary (source mean); `diff_src` is the difference estimator with f-hat = source mean. Both are textbook. | The textbook does not say how the auxiliary should be built from other models, or when it transfers to a shifted target; that is what is tested here. |
| Mozer et al. (stratified model-assisted estimation, 2602.12992; PPI = difference estimator, 2603.19160) | Stratified design plus prediction as control variate. | Surrogate-outcome setting (a model's prediction of the same unit's label); here the predictor is a model of which items a new model answers, trained on others, and the shift question is the point. |
| Item-difficulty-stratified sampling of items in educational testing (e.g. Kara & Cetin 2020, Angoff study; abstract only) | Precedent that difficulty strata reduce sampling error of an item subset. | Different population and target. Optional one-line precedent. |

Safe statements for the text:
- Stratifying on a difficulty summary of source models, randomising within strata and using HT/difference estimation is an application of classical survey methods; the paper does not claim a new estimator or a new design.
- What the paper adds is evidence: across 13 benchmarks and three shift regimes, the one-number source difficulty carries about as much of the gain as a learned item model; the learned model adds a small increment at a coverage cost on some benchmarks; and no estimator improves ranking within a target group at the tested n.
- Do NOT say "first to stratify by difficulty" or "first to use difficulty from other models". Within the searched scope (title/abstract, OpenAlex/S2, two passes) nothing closer than anchor points and tinyBenchmarks was found; that is absence in a limited search, not proof.
- tinyBenchmarks' "stratified" anchors and anchor-point clustering are the closest; compare in the text on (i) randomised vs deterministic items, (ii) one-number vs vector auxiliary, (iii) guarantee under model shift.

## What prior work leaves open (the gap)
1. Predictive methods carry a source-to-target transfer error; IRT/CAT methods can give model-based ability intervals, but none gives a *design-based, shift-robust* guarantee. Whether transfer error grows under shift is tested here independently on 13 benchmarks (Zhang et al. study the same question; not claimed as a new finding).
2. Item selection and prediction are tied together method by method; there is no decomposition separating "what source models tell us about difficulty/structure" from "what the target's own answers must supply".
3. No a-priori diagnostic says when source histories help before the target is run.
