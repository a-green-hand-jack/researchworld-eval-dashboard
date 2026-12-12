# Design (written before the main grid was launched)

## Question
How many comparisons must be changed -- removed, relabelled, or inserted -- to change a Bradley-Terry
(BT) leaderboard's ranking, how does that compare with the change produced by honest sampling noise, and
does it differ between evaluation designs (crowd votes, expert labels, model judge, sports)?

## Estimands (per leaderboard, per target event)
* Leaderboard: BT-MLE with a weak ridge prior (lambda=1e-3 on theta); ties = half a win each (y=0.5).
  Rank = order of theta.
* Target events: (T1) the #1 model is overtaken (by anyone); (Pr) the models at ranks r and r+1 swap,
  r = 1..10 (or fewer when the league is small).
* k*(event, operation) = the smallest number of comparisons whose modification makes the event happen.
  We can only compute a *certified upper bound* k_ub >= k*: a concrete set of k_ub modifications
  whose *exact refit* produces the event. (Exact k* is NP-hard-ish; tested against brute force on a toy.)
* Operations: drop (remove k existing comparisons), relabel (change outcome of k existing comparisons),
  insert (add k new decisive comparisons between any two models; the "vote rigging" analogue).
* Scale of a change: eps = k / n, n = number of comparisons in the leaderboard; also k itself, and the
  statistically standardised gap z_ij = (theta_i - theta_j)/se_ij  (se from the inverse Hessian).
* Honest noise benchmark: bootstrap (comparison-level, and question-level cluster bootstrap for MT-Bench)
  rank-swap probability for each adjacent pair; random drop of k comparisons (same k as adversarial).

## Methods (like-for-like: same fit, same data, same k)
* AMIP / influence-function first-order ranking (Broderick et al.; Koh & Liang) -> candidate set, then
  exact-refit bisection on k (static); then batched greedy with re-linearisation (adaptive).  k_ub = min of both.
* Baselines: random modification of k comparisons (honest noise analogue); "pairwise-only" attacker that may
  only touch comparisons between i and j (a naive attacker); for insert: all votes in the single best pair.
* Bootstrap CI-based rank-uncertainty (the standard leaderboard approach) for z-score calibration.

## Datasets (designs)
crowd: arena-55k (64 models, n=57,477), arena-140k (later period, bigger), webdev-arena-10k
expert: MT-Bench human judgments (6 models, n=3,355, 65 judges, 80 questions x 2 turns)
model judge: MT-Bench GPT-4 pairwise (n=2,400); LLM judges on the arena-55k battles (potsawee; 4 judges)
sports: NBA 1947-2015 regular seasons (each season a leaderboard; 53 franchises overall) + pooled all-time.
Controlled contrasts: (a) same arena-55k battles, human vs LLM-judge labels; (b) MT-Bench human vs GPT-4
on the same 6 models/80 questions; (c) size-matched subsamples of arena-55k to n of MT-Bench.

## Analysis -> grid property table
| analysis | needs | have |
| cross-design comparison of eps* | each design has T1 + Pr(r=1..10) for every op | yes by construction |
| size confound | arena subsampled to n=2400,3355,10000,57k, many replicates | yes (subsample grid) |
| league-size/season replicates in sports | every season 1947-2015 | yes |
| uncertainty of k* | bootstrap of the data B>=100 per leaderboard | yes, parallel by leaderboard |
| certificate validity | exact refit event flag for every reported k | stored column `verified` |
| robustness | ties dropped; lambda x100; NBA home-adv | extra columns in config |

## Validity tests before launching (see code/tests/)
1. closed form: two models, k* for drop/relabel/insert known exactly.
2. brute force on toy 3-model data: certified bound vs true min.
3. null: shuffled outcomes -> z ~ N(0,1)-like, no systematic k* shortfall; synthetic BT data -> hessian se
   matches bootstrap se; k* ~ c z sqrt(n) scaling.
4. exact refit == linear solve invariants (gradient ~ 0 at fit).

## Seeds
Seed = hash(dataset, leaderboard, task, repetition) with numpy SeedSequence; recorded in every result row.
Variance sources: data draw (bootstrap / subsample: varied), attacker (deterministic), random-modification
baseline (varied, R reps), judges and data snapshot (fixed, single snapshot).
