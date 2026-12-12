# Related literature: notes for Section 2 (idea-repo, for paper-repo#11 finding M1)

All entries are in `positioning/refs.bib` (41 added to the 14 already there). Metadata (authors, title, year, venue, DOI) was checked against
OpenAlex records; every work below was read at title-and-abstract level (the status key is [abs]); none was read in full. `Role` says how the
work relates to k*, z, tau: **closest** (same object or method), **baseline** (a comparison we would owe), **background** (tool or fact we use),
**other question** (same data or models, different question). `Pri` A = cite in the main text, B = cite if space allows (appendix or one clause).
"We do not run X" in the last section is a limitation to state in Section 6.

No claim of absence is made or needed: say "we study ...", not "no one has".

## (a) Uncertainty and rank inference for BT / Elo leaderboards
| key | Pri | Role | How it relates (from the abstract) |
|---|---|---|---|
| gao2023uq | A | background | Non-asymptotic expansions and uncertainty quantification for the BT(L) MLE and the spectral estimator, including sparse comparison graphs. This is the analytic route to the noise scale that we take from a bootstrap (z = gap / SD_boot). |
| ameli2025statistical | A | baseline (interval) | Statistical framework for Chatbot Arena rankings: factored tie model, covariance between competitors, tiers, new identifiability constraints. A different, model-based answer to "how uncertain is the order"; our z and the Phi(-z) check compare against resampling intervals, not against this model. |
| boubdir2024elo | A | other question | Studies reliability and transitivity of Elo for LLM evaluation and finds volatility and hyperparameter sensitivity of online Elo. Perturbation of the *algorithm's* inputs (order, hyperparameters), where we perturb the *votes*. |
| daynauth2025ranking | B | other question | Defines principles for ranking systems on head-to-head LLM comparisons and evaluates the robustness of several ranking algorithms. Compares aggregators; we compare aggregators only in Section 5.5 (BT, Davidson, win rate). |
| tang2025elo | B | background | Elo as online gradient descent under a misspecified, non-stationary BT model; motivates why we fit BT by maximum likelihood and treat online Elo as a different aggregator. |
| mogstad2024ranks | A | background | Marginal and simultaneous confidence sets for the ranks of populations whose features are estimated with error. The statistical treatment of rank uncertainty; Arena-style bootstrap rank intervals address the same question. |
| goldstein1996league | A | background | Statistical issues in comparing institutions in league tables: accounting for model-based uncertainty in the comparison, and the limits of such comparisons. An early statement of the question that z answers for a published ordering. |
| chen2019spectral, negahban2016rank, shah2015estimation | B | background | Top-K ranking and estimation from pairwise comparisons (spectral estimator, regularised MLE, Rank Centrality, minimax rates). Estimation theory for the BT model that our fits (MLE with a small ridge) belong to. |
| simons1999asymptotics | B | background | Asymptotics of BT MLE with a growing number of items: the regime of Arena-style boards. |
| lopez2018best, aldous2017elo | A | background (sports) | lopez2018best: models the role of randomness in game outcomes across the NFL, NHL, NBA and MLB (team strength, variability, home advantage). aldous2017elo: the simple sports model and the accuracy of Elo-type rating algorithms. Background for the NBA set-up (home advantage, noisy outcomes) and for Elo as a summary. |
| frick2025p2l | B | other question | Prompt-to-Leaderboard: BT coefficients conditioned on the prompt, trained on Chatbot Arena data. We study the single global board only. |

## (b) Benchmark noise and significance testing for LLM evaluation
| key | Pri | Role | How it relates |
|---|---|---|---|
| miller2024errorbars | A | background | Error bars for evaluations, treating questions as draws from a super-population and recommending clustered standard errors. Same logic as our cluster bootstrap by prompt / question / month. |
| madaan2024variance | B | other question | Quantifies variance in evaluation benchmarks (seeds, checkpoints). Variance of benchmark *scores*, not of pairwise-vote rankings. |
| bowyer2025clt | B | background | Argues that CLT-based error bars are too small for small benchmarks and recommends alternatives; relevant to the small MT-Bench board (3 355 votes, 80 questions). |
| card2020power, dror2018hitchhiker | B | background | Statistical power and significance testing in NLP; context for the pre-stated equivalence test and the choice of replicate boards as the unit of inference. |

## (c) Valid inference with LLM judges, and the judge as a design
| key | Pri | Role | How it relates |
|---|---|---|---|
| angelopoulos2023ppi | A | baseline (interval) | Prediction-powered inference: valid intervals when a small labelled set is combined with model predictions. The principled alternative for the human-vs-judge pairing we analyse descriptively. |
| boyeau2025autoeval | A | baseline (interval) | PPI applied to model evaluation with synthetic (AI-labelled) data. |
| dorner2025limits | B | other question | Shows that when the judge is no more accurate than the evaluated model, debiasing with a few human labels cannot cut the labels needed by more than half. A judge-versus-human question like our paired contrast, but about estimation efficiency. |
| gera2025justrank | A | other question | Studies LLM judges as *system rankers*, comparing the ranking they induce with a human ranking, and finds judge-specific biases towards systems. The same design contrast (judge vs human on the same systems) as our paired Arena contrast; we ask how many votes reverse the order, they ask how close it is. |
| gao2025reeval | B | other question | Controlled experiments on the components of an automatic LLM "bencher" (input set, judge, evaluation type, aggregation) and the drop in agreement when systems perform alike. |
| thakur2024judging | B | other question | Alignment of LLM judges with human annotators and their vulnerabilities. |
| wang2024fair, panickssery2024self | B | background | Position bias and self-preference of LLM judges. Why judge verdicts are not interchangeable with votes. |
| zheng2023judging (already cited) | A | data | MT-Bench human and GPT-4 judgments. |

## (d) Influence, robustness to dropping data, and the accuracy of first-order approximations
| key | Pri | Role | How it relates |
|---|---|---|---|
| hampel1974influence | A | background | The influence curve: the first derivative of an estimator viewed as a functional, used to study local robustness. The per-vote influence psi in our decomposition is a finite-sample analogue. |
| cook1977detection | A | background | Judges the contribution of each data point to a least-squares fit. An early case-influence measure, in the line that leads to AMIP and to our per-vote influences. |
| rousseeuw1984lms | B | background | A regression estimator that resists nearly 50% contamination of the data; the breakdown-point idea (how much contamination an estimator survives). k*/N is a breakdown-style quantity for a *conclusion* rather than for an estimate. |
| koh2019group | A | closest (method) | Asks whether influence functions stay accurate when large *groups* of points are removed: predicted and actual group effects correlate well, even where absolute and relative errors are large. The error we measure directly, for the BT fit, as tau_first vs tau_refit (Section 5.1). |
| basu2021fragile | B | background | Influence functions can be fragile in deep networks; for the convex BT fit the first-order error is measurable and we measure it. |
| koh2017understanding, broderick2020automatic, giordano2019swiss, huang2025dropping | already cited | closest | Unchanged. |

## (e) Manipulation, rank aggregation and "how many changes"
| key | Pri | Role | How it relates |
|---|---|---|---|
| xia2012vote | A | closest (question) | Studies the minimum number of vote operations a strategic agent needs to reach a goal in a voting system; for generalized scoring rules under i.i.d. votes it is 0, order sqrt(n), order n, or infinite. Our k* is the same kind of quantity, for a BT fit instead of a voting rule and on logged votes, so it is a natural reference for how k* scales with N. |
| elkind2009swap | B | background | Swap bribery: the price of changing votes depends on how much each is changed. Our flip counts every changed vote as one unit. |
| dwork2001rank | A | background | Rank aggregation techniques for combining rankings from several sources, designed with resistance to spam as a primary goal. Frames aggregation and its manipulation as one problem. |
| zheng2025cheating | B | other question | Null models achieve high win rates on automatic LLM benchmarks: gaming through outputs, not through changing logged votes. |
| min2025rigging, singh2025leaderboard | already cited | closest / other question | Unchanged. |

## (f) Overfitting and reliability of leaderboards
| key | Pri | Role | How it relates |
|---|---|---|---|
| blum2015ladder | B | other question | A reliable leaderboard for ML competitions under adaptive reuse of a holdout. Statistical reliability of a leaderboard from the participant side. |
| recht2019imagenet, roelofs2019meta | B | other question | Whether leaderboard gains survive a new test set and a meta-analysis of overfitting across competitions. Different perturbation (new data), same concern. |

## (g) Ties and the vote semantics
| key | Pri | Role | How it relates |
|---|---|---|---|
| tang2025draws | A | closest (assumption) | Questions whether a draw means two models are equal and finds that ignoring rating updates for draws improves outcome prediction on three arena datasets. Our "tie = half a win" is the modelling choice this challenges; we say so as a limitation. |
| xu2025nontransitivity | B | background | Non-transitive LLM-judge preferences make rankings depend on the baseline; round-robin + BT is proposed. Supports using BT on all pairs. |

## Baselines and checks we do not run (state as limitations)
1. Analytic standard errors for the BT MLE (gao2023uq) and the factored-tie/covariance model (ameli2025statistical): z uses a bootstrap only.
2. Simultaneous rank confidence sets (mogstad2024ranks): we use the pair-wise reversal frequency and Phi(-z), not a rank confidence set.
3. Prediction-powered intervals for the judge boards (angelopoulos2023ppi, boyeau2025autoeval): not computed.
4. The code of Huang et al.: not read or run; our S1 is an AMIP-style first-order search with an exact-refit verification, written independently.
5. Online Elo (boubdir2024elo, tang2025elo) and non-BT or draw-aware rating models (tang2025draws, xu2025nontransitivity): not run; ties are half a win and Davidson is the only other tie model.
6. Prompt-conditioned leaderboards (frick2025p2l): not studied.
