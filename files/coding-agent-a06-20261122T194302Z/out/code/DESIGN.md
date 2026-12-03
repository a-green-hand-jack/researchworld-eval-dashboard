# DESIGN RECORD (written before the full LLM matrix runs and before any analysis aggregate was computed)

Study: how far is the score of an auto-tuned configuration, reported on the tuning benchmark, from its score on new
questions; what drives the gap; does it change conclusions; which reporting protocols are reliable.

## 0. Setting and compute facts
- Benchmark: MMLU-Pro test (rev b189ec76...), 12,032 questions. Eligibility filter: question block (question + 10 options)
  <= 400 Qwen tokens: 11,244 of 12,032 (93.5%) eligible; 788 longer questions are excluded (claims are about this
  eligible population). Eligible questions are put in one fixed random permutation (seed 2024); the **pool P is the first N
  questions of that permutation** (N = number completed, target 2500 for Qwen2.5-1.5B-Instruct, 3000 for Qwen2.5-0.5B-Instruct).
- The machine has a cgroup quota of 4 CPUs (nproc says 40; 40 threads gave 30 tok/s, 4 threads 348 tok/s on 0.5B fp32). No GPU, no
  LLM API key. => LLM = small open models, scored by next-token letter logits (direct answering, no chain of thought).
  bf16 was 3-4x slower than fp32 on this CPU; dynamic int8 destroyed accuracy (see RULE_CHANGES). So fp32.
- Job plan: one process at a time (4-CPU quota). (1) Qwen2.5-1.5B-Instruct N=2500, ~25 s/question => ~17 h. (2) Qwen2.5-0.5B-Instruct
  N=3000, ~7 s/question => ~6 h. Chunks of 25 questions are saved; a prefix of the permutation is a valid random pool, so
  partial results are usable. Analysis code is developed on partial chunks (niced) while the jobs run.
- Configuration space ("program" = one LLM call with a prompt template): config = (demo set d in 0..4) x (instruction i in 6)
  x (answer lead l in 3) = 90 configs, id = d*18 + i*3 + l. d=0 zero-shot, d=1..4 random 3-shot subsets (seed 12345) of the
  70 validation questions (letter only). Instruction and lead are placed AFTER the question (so the question KV-cache is
  shared across the 18 suffixes; code validated against naive full forward: max |logit diff| 2e-5, identical argmax).
  Outcome Y[item, config] = 1 if argmax over the 10 option-letter logits equals the gold letter.
- Caveat fixed in advance: absolute accuracies are low (small models); the study is about the selection gap, not the models.

## 1. Procedures ("auto-tuners") simulated on the cached matrix
Each replicate: draw search set S (n items w/o replacement from P), candidate set C (m configs w/o replacement from 90),
"fresh" set F = P \ S. Replicates r = 1..R, R = 2000 per cell (common random numbers across methods within a replicate).
- GRID(C): argmax of accuracy on S over C; ties broken uniformly at random.
- SH(C): successive halving over items: stage 1 on n/4 items (all of C), keep top half, stage 2 on n/2 items (superset of stage-1 items),
  keep top half, stage 3 on all n items; stop when 1 config remains (continue halving every stage; if >4 survivors after stage 3, take argmax on S).
  Reported score = survivor's accuracy on all of S.
- COORD: coordinate ascent on the factored space (start random config; sweep demo, then instruction, then lead, then repeat once more; each
  coordinate set to the argmax on all n items of S given the others); candidate set = all 90 (it is a search over the whole space).
Primary procedure = GRID. SH and COORD are secondary (exploratory).

## 2. Definitions
- naive score = accuracy of selected config j on S. fresh score = accuracy of j on F. gap G = naive - fresh (percentage points).
- Target of all reporting methods: fresh accuracy of the **selected final config** (what the reported system will do on new questions).
- Estimates/CIs, all applied to the same replicate:
  M0 naive Wald 95% CI around naive score.
  M1 holdout(h): split S into search (1-h)n and report hn items (h in {0.2, 0.5}); select on search part; report accuracy on the report part with Wilson 95% CI. Final config = the one selected on the search part.
  M2 5-fold cross-fitting: selection on 4 folds, evaluate on the held-out fold; estimate = mean held-out accuracy; CI = Wald on pooled held-out item outcomes. Final config selected on all S (secondary target: mean fresh accuracy of the 5 fold-selected configs).
  M3 bootstrap optimism correction (B=200 item resamples of S): corrected = naive - mean_b[acc_{S_b}(j*_b) - acc_S(j*_b)], j*_b = procedure re-run on bootstrap sample; interval = corrected +/- 1.96 * Wald SE of naive.
  M4 simultaneous (max-t) interval over the candidate set C (all configs the search can reach): item-bootstrap (B=1000) of max_j |p*_j - p_j|/se_j; interval p_hat_j* +/- c_{0.95} se_j*. Valid for any selection rule that stays inside C and reports the full-S accuracy.
  M5 conditional (polyhedral / "inference on winners") CI and median-unbiased estimate for GRID only: Gaussian X ~ N(theta, Sigma_hat/n), selection {X_j >= X_k all k}, truncated-normal conditional CI by inversion, Sigma_hat from item-level data (with finite-population factor 1-n/N). Expected to be invalid for SH/COORD (adaptive), reported there as a stress test.
  M6 oracle-free reference: "extra fresh set": report accuracy of the GRID-selected config (selected on all n items) on h*n additional items drawn from F (cost = extra items; different budget accounting from M1; shown as the reference).
- Item-budget accounting: for M1 the total item budget is n; M6 uses n + hn.

## 3. Hypotheses, decision rules, cells
Primary grid: n in {50, 100, 200, 400}; m in {2, 5, 15, 45, 90}; model Qwen2.5-1.5B (primary), Qwen2.5-0.5B (replication). R = 2000.

| hypothesis | grid cells | statistic / decision rule | testable? |
|---|---|---|---|
| H1 Gap exists and is practically large | GRID, m=90, n=100, 1.5B | mean G over replicates with 95% CI (mean +/- 1.96 SE over replicates). Supported if CI lower bound > 0 and mean G >= 2.0 pp; refuted if CI includes 0. | y |
| H2a Gap shrinks with n | GRID m=90, n=50..400 | slope of log(mean G) on log n; predicted in [-0.8,-0.3]; refuted if slope > -0.2 or CI includes 0 | y |
| H2b Gap grows with m | GRID n=100/200, m=2..90 | paired difference mean G(m=90) - mean G(m=5) > 0 with CI > 0; also monotone non-decreasing across m (tolerance 0.3 pp) | y |
| H2c Gap is predicted by Gaussian max theory | all GRID cells | Gaussian-approximation prediction (X ~ N(theta_pool, Sigma_pool (1-n/N)/n), same selection, same target theta_pool over P\S treated as theta) vs observed mean G. Supported if |pred - obs| <= max(0.5 pp, 25% of obs) in >= 80% of cells | y |
| H2d Gap is smaller when true config spread is larger and when configs are correlated | restrict C to the 18 configs sharing demo set d (low spread) vs random 18 across d; plus synthetic study with controlled spread/correlation | mean G(low spread) - mean G(high spread) > 0 with CI > 0 at n=100 | y |
| H3 Adaptive searches (SH, COORD) also have gaps | SH, COORD, n in {100,200,400}, m=90 | mean G with CI; compared with GRID at m=90 by paired difference; exploratory, no directional prediction | y (exploratory) |
| H4a False improvement claims vs baseline | GRID m in {15,90}, n in {50,100,200,400}; baseline = (i) default config id 0 (zero-shot, no instruction, "Answer:"), (ii) oracle baseline = config with highest accuracy over all of P, removed from C | claim = one-sided paired z test on S (diff of 0/1 outcomes, z > 1.645) for naive; for M1(h=0.5) the same on report half; for M4 claim = simultaneous lower bound of (p_j - p_base) > 0 (max-t over C). False claim = claim made and fresh difference F(j) - F(base) <= 0. Under (ii) every claim is false by construction up to fresh noise; naive false-claim rate expected >> 5%; methods M1, M4 expected <= 5% (+MC tolerance 1 pp) | y |
| H4b Unequal tuning budgets distort comparisons | A = GRID over m=90, B = GRID over m=5 (random subset), same S; control: A,B both m=15 disjoint random subsets | reported diff = naive_A - naive_B; overstatement = reported - fresh diff, mean with CI; also P(reported >= 2 pp and fresh <= 0). Control expected overstatement ~0 (symmetry check) | y |
| H5 Reporting protocols | GRID primary grid with m in {15,45,90}; also SH/COORD (n in {100,200,400}) | per method: mean bias (est - fresh), RMSE, coverage and mean width of 95% CI. "Reliable" := |bias| 95% CI inside +/-1.0 pp and coverage >= 94% in every cell of GRID n in {50..400}, m in {15,45,90}. Naive predicted unreliable. Among reliable methods the best = smallest mean CI width (intervals) / smallest RMSE (points); a method that is reliable only for GRID and fails for SH/COORD is reported as such | y |
| H6 Cost of holdout | GRID, M1 vs full-S search | mean fresh(j) of M1-selected minus full-S-selected (the item cost of not using the held-out items for search) | y |
| H7 Synthetic calibration (exact truth) | item-response generator: items i, configs j, P(Y=1)=sigmoid(a_i + u_j), u_j ~ N(0, tau^2), tau in {0, 0.1, 0.3}; a_i ~ N(mu, s_a^2), s_a in {0.5, 1.5}; n in {50..400}, m in {5,15,90} | same metrics as H5 against the exact true accuracy (computed from the generator) | y |
| H8 Null world on real data (all configs equal true accuracy) | real matrix with config labels permuted independently within each item | G should equal the pure-noise selection bias; M0 mean bias > 0, M1-M5 ~ 0 | y |

Dropped/not tested: effects of different benchmarks and chain-of-thought/multi-stage programs (not in grid; stated as limitation); effect of distribution shift between S and F (S and F are iid draws from the same pool).

## 4. Threat check
- Scope of filters: eligibility filter removes 788/12032 (6.5%) long questions; claims restricted to the filtered population; print of unfiltered counts above. Candidate sets in the claims are the whole 90-config space, nothing top-k filtered.
- Units/scale: all accuracies in percentage points on the 0-1 outcome scale; Gaussian theory uses covariance of item outcomes with the same 0/1 scale.
- Censoring/resolution: n>=50 gives accuracy resolution 2 pp; R=2000 gives MC SE 0.5 pp on coverages near 95%; no run-length caps.
- Selection confounds: demo sets are drawn from the validation split only (never from the pool); no hyper-parameter of any estimator is tuned on F. Pool-level choices (N, eligibility filter, M0-M6 definitions, thresholds) are fixed in this file before aggregates. The 'default' baseline config id 0 was fixed here a priori; the oracle baseline uses pool accuracy by definition (flagged as oracle).
- Replication: random components = (a) pool draw (fixed permutation, not re-randomised), (b) S draw, (c) C draw, (d) tie-breaks, (e) bootstrap draws, (f) LLM outputs (deterministic, fp32 argmax, cached). A new seed re-randomises (b)-(e) only; (a) and (f) fixed. All uncertainty statements are therefore conditional on the pool P; the 0.5B model gives a second pool-model combination; a split-pool sensitivity check (disjoint halves of P, re-sampling S within each half) is run for H1/H5 headline cells.
- Exact identities: control A,B equal-budget (H4b) and the Gaussian-vs-synthetic checks serve as code validation, not findings; fresh set definition F = P\S makes naive-fresh telescoping exact: mean over S of the item outcomes plus the fresh mean reproduce the pool mean (unit test).
- Power: R = 2000 replicates per cell; gap SD per replicate ~3-5 pp => SE of mean gap ~0.1 pp. Unit of replication is the S draw, not independent pools.
- Target noise: fresh accuracy is itself estimated on |F| = N-n >= 2100 items (SE ~1 pp per replicate); this adds variance but no bias to bias estimates and slightly lowers measured coverage-in-expectation never raises it; coverage numbers are reported against fresh accuracy as defined and also against a pool-level target in H7 (synthetic exact).

## 5. Reproducibility items
Seeds: pool permutation 2024, demo sets 12345, simulation seeds = 1000 + cell index. Code in /work/code; results in /work/results; figures/tables generated by scripts listed in README.

## 6. Clarifications v2 (written before any analysis aggregate existed; LLM matrix job already running, unaffected)
- **Truth/target.** Truth of config j = its accuracy over the whole pool P (theta_P(j), exact, noise-free); S is drawn w/o replacement from P.
  This is the "population" the tuning benchmark is a sample of, so the held-out score of a *new* iid draw has expectation theta_P(j).
  (Using F = P\S as truth would add finite-pool artefacts: E[G_F] = N/(N-n) E[G_P] and would add target noise.) Finite-pool artefact
  that remains: S is part of P, so Wald-type SEs without finite-population correction are slightly conservative (factor sqrt(1-n/N) <= 0.92 at n=400),
  and the M1 truth theta_P(j) differs from the expected held-out-half accuracy by about |Q|/(N-|Q|) * (selection optimism of the search half) (<= ~0.4 pp at n=400, h=0.5).
  The synthetic study (infinite population, exact truth) is the check that these are artefacts. Wherever "fresh set F=P\S" appears in sections 2-4, read theta_P; the unit test checks the identity
  mean_F = (N theta_P - n naive_S)/(N-n) for the selected config.
- **SH** (exact): stage 1 = all m candidates on the first n/4 items of S (S is in random order), keep ceil(m/2) best; stage 2 = on the first n/2 items, keep ceil(m/4)... i.e. top half of survivors; stage 3 = on all n items, select argmax among survivors. Reported score = accuracy on all of S.
- **Bootstrap** B: M3 uses the first 200 of the B=1000 bootstrap draws used by M4. Bootstrap draws are item resamples with replacement of the n items of S.
- **H4a**: the baseline config is excluded from the candidate set; m=90 therefore means all other 89 configs.
- **H2d**: "low spread" candidate sets = 18 random configs sharing one demo set (all 18 drawn within demo set d; d uniform over 0..4 per replicate); "high spread" = 18 random configs from all 90.
