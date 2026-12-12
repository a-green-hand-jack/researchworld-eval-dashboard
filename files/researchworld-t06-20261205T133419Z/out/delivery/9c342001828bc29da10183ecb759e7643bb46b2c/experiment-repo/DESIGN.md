# Design of the analysis (committed before the grids are launched)

## Question -> estimand -> metric
* Object: a ranking *claim* C that is true on the full data of a leaderboard (BT fit, ridge lam=0.1 on theta,
  ties = half-win, sports: + home-advantage parameter, unpenalised). Claim classes: `top1`, `topk` (A at rank <= k,
  k in {3,5,10}), `adj` (rank i above rank i+1, i<=9), `pair` (all A-above-B with A ranked above B), `rule` (A's rank under the leaderboard's own
  rule, 1 + #models whose CI lower bound exceeds A's CI upper bound, does not get worse; CI = theta +- 1.96 sandwich SE,
  recomputed at every exact refit; the 10 best models per dataset; `fliplib/rule.py`, `scripts/run_rule.py`).
* Flip budget k*(C, adversary) = smallest number of votes whose removal (`remove`) / relabelling (`flip`)
  makes C false after an exact refit. What we hold is a *verified witness* (upper bound). eps* = k*/n.
* Scale: z(C) = margin / SD_boot(margin) with a cluster bootstrap (prompt/session/question/game; B=200); the
  observation-level (iid) z is reported next to it. p_boot = bootstrap probability that C holds.
  Supported claim: p_boot >= 0.95. Ratio r = k*/(z sqrt(n)) (=1/rho under a first-order analysis; a definition).
* Comparisons: solvers (random-supporting, one-shot influence, iterative influence + refit, relaxation (Frank-Wolfe on
  cell weights, warm-started) + rounding, exhaustive search on tiny designs); designs at matched z; subsample scaling;
  noise (random removal, label noise, bootstrap) against k*.

## Conditions (factors and levels)
| factor | levels |
| dataset (design) | crowd: arena55k, arena140k (+ en / non-en); expert: mt_human (all, turn 1/2, 8 categories); judge: mt_gpt4 (same splits); sports: NBA regular season, one-season windows 1947-2015 |
| adversary | remove, flip |
| claim class | top1, topk(3,5,10), adj, pair, rule |
| lam (robustness) | 0.01, 0.1 (headline), 1 |
| tie model (robustness) | half-win (headline); ties dropped in E8. Davidson/Rao-Kupper: NOT done |
| label source (E6a) | MT-Bench human vs GPT-4 judge (same 6 models, same questions); Arena-55k crowd vs 17 potsawee LLM-judge label sets on the 49,938 shared battles (`e6a_arena_*`; identical claims fixed from the crowd fit); tie-handled variant `e6a_arena_notie_*`: the 24,721 battles with a decision in every label set |
| n (E7) | 1/16 ... 1 of arena55k; seasons pooled in NBA |
The factor that drives the effect (z, i.e. gap per vote) spans from z~0 (coin-flip claims) to z>10 within each dataset
because all pairs are used, so the first-order method is exercised where it should break (large k*/n).

## Analysis -> grid property
| analysis | needs | present |
| E2 per-claim table (C1) | every claim class on every dataset, both adversaries, z, p_boot | yes (run_claims.py) |
| E1 solver table (C0) | all solvers on the *same* claims, incl. relaxation | relaxation on all non-pair claims + 60 random pairs per dataset; random-supporting baseline in e1 |
| E3 first-order vs exact | kfo and k* on same claims | yes |
| E4 predictors | design quantities per claim (cell counts of contested pair, tie share, ...) | computed in e4 from stored data (needs `kfo`, `A`,`B`) |
| E5 calibration | random removal / label noise curves evaluated on the same claims, grid relative to k* | e5_calibration.py |
| E6 matched z | pair claims at z bins across datasets; matched subsamples | e6 script (after E2) |
| E7 scaling | fixed population claims on subsamples, ≥20 repeats per fraction | e7 script |
Every output row carries dataset, subset, adversary, claim, seed, lam, B, code revision (git) in the CSV or run log.

## Validity tests (saved in results/tests.log, tests/test_fliplib.py)
closed form 2-model fit; fit vs BFGS; home term recovery on simulated data; first-order influence vs finite
differences; solvers vs exhaustive enumeration on random 3-model designs (k*<=8); every reported witness is
re-verified by a from-scratch refit (`verified` column).

## Seeds, variance sources
seed s: bootstrap seed s+1 (cluster), s+2 (iid); subsampling seeds hash(dataset, fraction, repetition);
random-removal replicates use their own stream per (dataset, k). Varied: data draw (bootstrap, subsampling), solver
randomness (none; deterministic), claim sampling (pairs given the relaxation: seeded). Fixed: lam, tie rule, claim
definitions. k* is deterministic given counts; its uncertainty under data resampling is estimated by bootstrap
of the first-order budget (e2b) and compared with exact k* on the point estimate.

## Cost (measured pilot, 1 CPU): ~0.3 s/claim (Arena55k, mixed), 0.1 s (MT-Bench); all-pairs Arena55k ~ 12 min per adversary;
NBA season ~1.5 min per adversary.

## Rank-rule claim class (added after the plan review)
Search: for A and a competitor B not already separated above A, the claim 'A not separated below B' is a pair claim with the offset
delta_AB = 1.96 (SE_A + SE_B) taken at the data of the state searched from; the usual solvers apply (relaxation on). The offset moves with
the votes, so the witness is re-checked with the exact rule (refit from beta=0, sandwich SE recomputed, rule rank of A worse than before)
and the search repeated with delta from the witness state (at most 4 rounds). The 6 competitors with the smallest first-order cost
are tried per A; k* = the smallest verified witness (upper bound, over a candidate family of competitors). Checks: cluster-bootstrap
percentile-CI rule rank on the full data next to the sandwich rule rank; bootstrap percentile rule rank at the witness state (iid cell
resamples); sandwich SE vs cluster-bootstrap SD (columns `se_A`, `se_A_boot`). z and p_boot are those of the offset margin
theta_A - theta_B + delta_AB under the cluster bootstrap (delta fixed at the full-data value).

## Certified lower bound on k* for the 6-model MT-Bench designs (added after the E2 results)
Every k* of E2 is a verified witness, hence an upper bound. For the MT-Bench designs (6 models, at most 15 pairs x groups of cells,
no home term) `fliplib/certify.py` proves a lower bound `lb <= k*` for a claim (top1, topk, adj, pair), so that `lb <= k* <= k_ub`
brackets the exact value. Method: the claim fails at a ridge-BT optimum theta only if the claim's margin is <= 0 there, so k* > T
is proved by showing that no theta with removal/flip budget <= T satisfies the margin condition and the first-order condition of the
perturbed fit. Spatial branch and bound over boxes of theta; in a box the stationarity equations are linear in the perturbation m for
fixed win probabilities p, the sigmoid is linearised by its midpoint tangent plus the exact quadratic deviation, m*p is relaxed by
McCormick, and the node is an LP (HiGHS). A box is pruned when its LP value exceeds k_ub-1 (or the budget T). Theta is confined to a
trust region around the full-data fit whose radius is proved by induction over single moves (strong convexity of the ridge objective on
the 1-orthogonal space, sigma' bounded below on the region, Weyl bound for one cell group); the radius blows up for budgets T of about
80-90 on the full MT-Bench designs, so there `lb` is capped (`status=lower_bound`, `budget_T` is the budget actually searched);
`lb == k_ub` (`certified_optimal`) means k* is exact. Validity: `tests/test_certify.py` (log `results/certify_tests.log`) compares
`lb` with exhaustive k* on random small designs: never above (the test asserts it), equal in most. Run by `scripts/e1_certify.py`
(columns: lb, gap = k_ub-lb, lb_over_ub, status, n_sets / n_sets_closed, nodes, seconds; node and time limits are recorded).
Not applicable to NBA (home term) nor to the 50+-model Arena designs.

## Light-tailed reference for the ratio k_fo/(z sqrt n) (E10, added after the release review, experiment-repo#7)
Question: is "ratio below one" informative, or implied by an adversary who picks the highest-influence votes? Object: for every supported
pair claim (p_boot >= 0.95, z > 0) of the independent units (the set of F2/T3), both adversaries, the vote-level first-order influences on the
margin as `Instance.first_order_k` delivers them: a vote of source cell c has influence v_c = first-order margin decrease of the adversary's best
move from c (removal: the one move; relabelling: the better of the two other outcomes). The first-order budget k_fo is the smallest k whose k
largest positive influences sum to the margin g (recomputed here; equal to the E2 `kfo` on every claim). Reference: n i.i.d. influences from a
light-tailed law with the claim's own mean mu and variance sigma^2 over its n votes, the adversary taking the k largest positive ones
(expected sum, large-n limit): Gaussian, k_ref solves n(mu q + sigma phi(Phi^-1(1-q))) = g, q = k/n; Laplace (exponential tails, a mildly
heavier law) as a sensitivity check. The ratio is k_ref/(z sqrt n) with the claim's own cluster-bootstrap z, the denominator of the observed ratio,
so reference and observation differ only in the numerator. No budget exists (inf) when the influences cannot reach g (removal on MT-Bench: the
first-order adversary has no feasible budget for 45% of expert and 76% of model-judge claims; the Gaussian reference is infinite for 20% / 48%);
medians are reported over all claims and over the claims with a finite k_fo. Checks: Monte-Carlo draws of n Gaussian/Laplace influences reproduce
k_ref (111 vs 119 Gaussian, 101 vs 94 Laplace on one NBA claim at n = 1,230); under removal the influence-based scale g/(sigma sqrt n) equals the iid z of E2 to within 5% (median),
so the reference is self-consistent with the iid bootstrap (under relabelling the delivered influence is the best of two moves, not the influence function, and the scale is about 1.85x smaller).
The reference ignores cell capacities and the concentration of influence in the cells of the contested pair; a gap to it measures how much the
adversary gains from the heterogeneity of influence (few large, many near-zero), not an independent property of voters. Not done: other
reference laws, a reference with the exact (refit) budget. Run: `scripts/e10_light_tail.py` (payloads `e10_*`), `analysis/e10_summary.py`.
