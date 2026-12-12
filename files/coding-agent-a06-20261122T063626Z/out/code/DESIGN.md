# DESIGN RECORD (written before the full LLM grid and before any simulation sweep)

Seed root: 20261122. Everything below is fixed before any outcome on pool data is aggregated.
Smoke tests / pilots so far (disclosed): (a) speed benchmarks of 60-200 random MMLU-Pro test questions
(accuracy printed, 0.13 for Qwen2.5-0.5B, 0.35 for Qwen2.5-1.5B on 60 q; not used for any decision except model choice);
(b) pilot of config (instr 1, no demos) on 100 questions `perm[-100:]` that are DISJOINT from the pool: acc 0.32.
The int8-dynamic-quantised model was tested and rejected (argmax agreement with fp32 only 0.2). llama.cpp was tried and abandoned (hung).

## 0. Question and setting
A "system" = a prompt configuration c of a fixed LLM. An "optimizer" searches configurations on a dev set D of n labelled
questions and returns c*. The usual report is R = accuracy of c* on D. Target: theta(c*) = accuracy of c* on fresh questions.
Gap G = R - theta(c*). We measure G, what drives it, what it does to conclusions, and compare reporting protocols.

## 1. Real-LLM data (the "matrix")
* Benchmark: MMLU-Pro test split (12,032 q; HF revision b189ec76...), no filtering (all 14 categories, all question lengths, 4-10 options).
* Pool: `perm = np.random.default_rng(12345).permutation(12032)`; pool = perm[:1500] (6 chunks of 250, in this order);
  pilot questions perm[-100:] are never in the pool; demonstration questions come from the 70-question validation split.
* Model: Qwen2.5-1.5B-Instruct, fp32, CPU (4-CPU cgroup quota), deterministic. Score = argmax over the valid option letters of the
  next-token logits after the prompt "... Answer: " (chat template, default system prompt). x[c,k] in {0,1}. The 10 letter logits are cached.
* Configuration grid: 6 instructions (INSTRUCTIONS[0..5] in code/configs.py) x 8 demonstration sets (0 = none; sets 1..7 = 1,2,3,3,4,5,5
  random validation demos, seed 7) = 48 configurations. c0 = (instruction 1, no demos) is the "standard hand-written prompt" baseline.
* Run order: chunk-major (all 48 configs on chunk j before chunk j+1). Whatever number of complete chunks exists on day 4 is N for the analysis
  (target N=1500; if fewer, N=250*m; the analysis code takes N from the files; the number is stated in the paper).
* The first complete chunk (250 q) is used to debug analysis code (pilot); it is NOT excluded from the final analysis (disclosed).
* Truth: theta_D(c) = mean of x[c,.] over pool \ D (fresh questions; N-n of them). Dev sets D are simple random samples without replacement of size n.
  Everything is conditional on this pool and grid; pool/grid sampling variability is NOT in the intervals (limitation); a question-bootstrap-of-pool
  sensitivity check is "optional" (drop first).

## 2. Optimizers (all see only x[:, D]; return c* in the grid)
* RS(B): B configs drawn uniformly without replacement from the grid (independent of D), evaluate all on all of D, argmax, ties broken uniformly at random. B in {1,4,12,48}.
* TPE(T): MIPROv2-style loop re-implemented over the cache (NOT DSPy code): optuna TPESampler(seed, default settings) over categorical (instruction, demo-set);
  each trial scores the sampled config on a random minibatch of min(35,n) dev questions; every 5th trial the config with the best running minibatch mean is evaluated on all of D;
  output = best fully-evaluated config. T in {20, 60}. Visited set = all configs sampled.
* CA: coordinate ascent: random start; sweep instructions (full D) with demo set fixed, then demo sets with instruction fixed; repeat until no change (max 4 rounds). Visited set = all evaluated.
* n in {25, 50, 100, 200, 300}.

## 3. Reporting methods (each returns an estimate and a nominal 95% CI for the accuracy of the config it reports on)
| id | method | ships | target |
|---|---|---|---|
| NAIVE | R and Wilson CI on D | c*(D) | theta_D(c*) |
| SPLIT(f=0.5) | search on random half D_S, report accuracy of its c* on other half D_R (Wilson) | c*(D_S) | theta_D(c*(D_S)) |
| CF5 | 5-fold cross-fitting: search on 4 folds, score on the 5th, pool; CI = Wilson on pooled n (ignores fold dependence; coverage is measured, not assumed) | c*(D) (all data) | theta_D(c*(D)) (procedure-level estimate, expected to be conservative: folds use 0.8n) |
| OB | bootstrap optimism correction: 100 resamples of D, rerun the same optimizer on each, err_b = acc_{resample}(c*_b) - acc_D(c*_b); estimate = R - mean(err), CI = [R - q97.5(err), R - q2.5(err)] | c*(D) | theta_D(c*(D)) |
| MT-V | max-t simultaneous CI: R +/- q*s, q = 95% quantile of max_{c in V} |t*_c| over 1000 Gaussian-multiplier bootstrap draws, V = visited set of the optimizer, s_c = sqrt(p~(1-p~)/n) with p~ = (np+2)/(n+4) | c*(D) | theta_D(c*(D)) |
| MT-G | same but V = whole grid (valid for any optimizer returning a grid member) | c*(D) | theta_D(c*(D)) |

Statistics per cell (optimizer x n x method), R_rep replications of the dev draw (common random numbers across methods): bias = mean(est - target),
RMSE, coverage of the CI (MC SE reported), mean CI width, mean shipped quality theta_D(shipped) - and for NAIVE the gap G itself.
Replications: RS 4000, CA 2000, TPE 1000 per (n) cell (OB under TPE: 200 reps at n in {50,100,200}, drop first if time-limited). Common random numbers: the dev-set draw is shared by all optimizers and methods within (n, rep).
Power: MC SE of a coverage near .95 is 0.5pt at 2000 reps (0.7pt at 1000); of the mean gap about 0.1pt (4000 reps); effects smaller than 1pt coverage are not claimed.

## 4. Hypotheses, statistics, decision rules
| id | hypothesis (falsifiable prediction) | grid cells | statistic / decision rule | testable? |
|---|---|---|---|---|
| H1 | Naive report is optimistic: mean gap > 0 for searching optimizers | RS(12), RS(48), TPE, CA at every n | mean G with 95% MC CI; supported if CI excludes 0 and mean G >= 0.5pt at n=100 for RS(48); RS(1) is the control: mean G within +-0.3pt of 0 | y |
| H2 | Gap shrinks with n and grows with search size | RS(B), all n, B | slope of log mean-gap on log n (OLS over 5 n) with bootstrap CI over cells' MC; slope in [-0.6,-0.2] and monotone increase in B at n=100 (all pairs of B-adjacent means differ in the predicted sign with 95% MC CI) | y |
| H3 | Gap is governed by idiosyncratic (config x question) noise, not binomial noise: Prop. 1 bound holds, and a Gaussian plug-in prediction from the full-pool covariance matches the simulated gap | RS(B), all n, B | (i) simulated mean gap <= Bernstein bound sigma_eps*sqrt(2 ln B / n) + 2 ln B/(3n) in all cells, where eps_c = x_c - mean_{c' in candidate set} x_c' centred, sigma_eps^2 = max_c Var(eps_c) computed on the full pool (bound derived in the paper appendix); (ii) median relative error of plug-in prediction < 20% over RS cells with B>=4; also report ratio sigma_eps^2 / (p(1-p)) | y |
| H4a | Naive CI undercovers | RS(12), RS(48), TPE, CA, n in {50,100,200} | coverage of NAIVE CI < 90% at n=100 for RS(48) | y |
| H4b | Reported tuning gain over c0 is overstated | all searching optimizers | mean( [R - acc_D(c0)] - [theta(c*) - theta(c0)] ) > 0, 95% MC CI | y |
| H4c | False claims of superiority over an independently chosen baseline: baseline b = argmax of accuracy over 300 questions drawn from pool\D (independent "previous work"); claim = one-sided paired z-test (alpha .05) on dev data that c* beats b; false claim = claim and theta(c*) <= theta(b). Compare NAIVE, SPLIT, MT-G (family = {c - b}) | RS(48), TPE(60), CA; n in {50,100,200} | P(false claim) per method; NAIVE expected > 5% (supported if MC CI lower bound > 5% at n=100 RS(48)); valid methods expected <= 5% (supported if MC CI upper bound >= .. i.e. point estimate <= 6%) | y |
| H5 | Reliable reporting: SPLIT and MT-G have coverage in [93%,97%] in every cell (RS, TPE, CA); MT-V undercovers for adaptive optimizers (TPE, CA) in some cell; OB undercorrects (bias > +0.3pt) at B>=12 | all | coverage, bias, width | y |
| H6 | Cost-benefit at equal total n: among methods with coverage in [93,100], the one with lowest RMSE is the primary recommendation; SPLIT costs shipped quality E[theta(c*(D))]-E[theta(c*(D_S))] > 0 | all | RMSE, shipped quality difference with paired MC CI | y |
| H7 | Synthetic generator: the scaling law and the bound of H3 hold over K in {2..1024}, n in {25..800}, and tau (true-spread) in {0, small, large}; naive gap -> 0 as tau*sqrt(n)/sigma_eps -> infinity | synthetic grid (code/synth.py) | same as H2/H3 | y |

Primary comparison (fixed now): at each (optimizer, n), compare reporting methods on (coverage, RMSE, shipped quality); the primary table is RS(48), TPE(60), CA at n=100.

## 5. Threat check
* Scope of filters: none on questions; the pool is a uniform random subset. Grid is a fixed design, not selected on outcomes. Unfiltered statistics: 12,032 test questions, mean 195 Qwen tokens (84.6% <=300 tokens); a 300-token filter would change population (long math questions) and save only 21% compute, so no filter.
* Units/scale: all accuracies are fractions in [0,1], reported in percentage points (pp). Real-matrix quantities (sigma_eps etc.) are computed on the same pool they are applied to, so no unit conversion across sources.
* Censoring/resolution: n and N are fixed; ties in dev accuracy at n=25 are common - broken uniformly at random (not by config index, which would bias toward low indices). Resolution of accuracy is 1/n (4pp at n=25): stated; the gap at n=25 is expected to be affected by ties.
* Confounds of selection: no choice (grid, thresholds, methods) is made using pool outcomes beyond the disclosed pilot; the baseline b in H4c is chosen on independent questions from pool\D; the baseline c0 is fixed a priori. TPE hyper-parameters are optuna defaults.
* Replication: random components = dev draw D (new per rep), RS candidate subset, TPE seed/minibatch draws, bootstrap resamples, multiplier draws, SPLIT/CF5 partitions; each rep re-randomises all of them via SeedSequence([root, cell, rep]). NOT re-randomised: the pool, the grid, the model (deterministic) - the paper says results are conditional on these.
* Exact identities: RS(1) must have mean gap 0 (up to MC) - used as code validation, not a finding. With B=|grid|, MT-G=MT-V identically (checked in tests).
* Compute: measured 78 tok/s for 1.5B fp32 on the 4-CPU quota (nproc reports 40 but cgroup cpu.max=400000/100000; 40 threads is slower: 127 vs 330 GFLOPS in a matmul test). Mean 195 tokens/q -> ~2.5 s per (config,question) -> 6.9 h per 250-q chunk of 48 configs; 6 chunks ~ 41 h. One process, 4 threads; analysis runs concurrently on whatever is left.

## 6. Job plan
1. `code/run_matrix.py` - one process, resumable, chunk-major (above). Priority 1. Log: logs/matrix.log; outputs results/logits/*.npy.
2. While it runs: write sim code (code/sim_real.py, code/synth.py, code/tests.py), debug on chunk 0 pilot; run the synthetic sweep (light, 1 core).
3. After >= 4 chunks (or all 6): full real-matrix sweep per section 3-4 (sharded by (optimizer,n) with a work queue), then figures/tables scripts, paper.
4. Optional / drop first: second model (Qwen2.5-0.5B, 3 chunks), pool-bootstrap sensitivity, per-category analysis.

## 7. Changes after launch
* 2026-11-22 (after matrix launch, before any real-data simulation output was aggregated; only a synthetic dry-run of the pipeline was inspected): added reporting method **EB** (empirical-Bayes shrinkage of the winner's dev accuracy towards the candidate-set mean, noise variance from the idiosyncratic component x_c - mean_{c' in V} x_c', CI = est +- 1.96 sqrt(Var(Z)/n + lambda s2_c); V = visited set; see code/lib.py:report_eb). It is an addition to the method table in section 3 and is judged by the same statistics (coverage, bias, RMSE, width). It is labelled exploratory in the paper because it was added after the design commit.
* Same date: the dry run suggested MT intervals are valid but wide because they are centred on the biased score; no decision rule was changed.
