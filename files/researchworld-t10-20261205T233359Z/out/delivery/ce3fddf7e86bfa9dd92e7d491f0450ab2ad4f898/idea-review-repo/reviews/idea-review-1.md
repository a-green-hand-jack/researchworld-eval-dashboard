# Review 1 of the idea (Brief at idea-repo 2eebe02)

Reviewed: the `Brief` page, `pilot/*.py`, `related_work.md`, `refs.bib`, and the source of `ppi-python==0.2.3` (`ppi_py/ppi.py`, read from the wheel).

## What is strong
- The question matches the objective, and a negative answer is allowed. "Not at all for the mean, here is why, and where there is slack" is a finding a venue can accept.
- Framing PPI-type intervals as `mean_L(psi-g)+mean_U(g)`, with slack set by the functional, is clean. It gives a computable floor and a reason for where gains appear.
- The refutation conditions are stated before the experiments. Reporting coverage before width, and widths only among valid intervals, is the right discipline.
- Related work is honest: it says the estimator class and its efficiency theory are older (semi-supervised inference), and it does not oversell the novelty.
- The pilot is labelled as a pilot, and it gets the direction of the floor right.

## Weaknesses and what would make it stronger (priority order)

### 1. The "PPI++ quantile baseline from ppi-python 0.2.3" does not exist (fix before any experiment)
`ppi_quantile_ci` in 0.2.3 has no `lam` argument. It is plain PPI (lambda=1) with control `1{f<=t}`, and it returns `grid[p>alpha][[0,-1]]`. Only `ppi_mean_ci` (and the OLS/logistic/Poisson functions) are power-tuned.
- The Brief's baseline list says "PPI and PPI++ from ppi-python — the strongest published methods applicable here (mean, quantile, ...)". That is wrong for quantiles.
- The pilot's `var_ppi++` is an idealised optimal-coefficient version, which is stronger than anything in the package.
- The study should say which quantile baselines it uses: package PPI (lambda=1), and its own power-tuned PPI++ quantile (lambda per t, or one lambda). Its implementation should be validated against the package at lambda=1.
- The slack headline (0.62-0.97) must be computed against the same object the experiments use. A weaker baseline inflates the gain, and a reviewer will check this.

### 2. A gain for the mean exists that the Brief overlooks: PPI++ never pools the labeled f-values
In `ppi_mean_ci`, the term for the mean of f uses only `Yhat_unlabeled`, with variance `lam^2 Var(f)/N`. The f-values on L are ignored there. The efficient estimator uses `L ∪ U`, i.e. `mean_{L∪U} m(f) + mean_L(Y-m)`, with variance `Var(m)/(n+N)`.
- The gain is real, needs no calibration, and is largest when n/N is not small. The suggested design has n up to 5000 against N = 10^4, so n/N reaches 0.5. In the supplied sets the natural n/N is very different (ballots about 1/76; census sets in the thousands vs ~3·10^5).
- "Mean: no slack, ratio 0.988-1.005" holds only for N→∞ and a calibrated g. It is not a statement about the fixed (L, U, f) setting at finite N.
- Write the floor and the PPI++ variance for finite n/N. Add "PPI++ + pooled f" as a separate arm. Report it as its own effect, not folded into "calibration".
- The closed form `sqrt((1-eta^2)/(1-r^2))` is the N=∞ special case. The Brief says "closed form" without that qualifier.
- The pilot is N=∞ and the population is the full pool, so it cannot show this effect.

### 3. The nearest relative is cross-PPI, and the Brief calls it "not applicable"
Cross-fitting a function of f trained on L (and averaging on U) is exactly what the proposed method does. Calibrated-score PPI is cross-PPI with a one-dimensional learned predictor `h(f)` (plus the PPI++ safeguard).
- Say so in the positioning. Include cross-PPI with a 1-D model of f as a baseline or a named special case, and state what is new beyond it (the PPI++-safe vector control, the quantile/test-inversion case, the floor, the n-boundary).
- State plainly how "predictor fixed" is read. Here the control `g=h(f)` is part of the inference procedure, fitted on L, exactly as lambda is. The predictions used on U are still `f`. A reviewer could call a calibrated `h(f)` "a new predictor"; the Brief should settle that interpretation against the objective ("不更换预测器").

### 4. Resampling design: with-replacement draws from the pool break cross-fitting and mis-specify small pools
- Duplicates of the same record in different cross-fit folds leak labels into `g`. This makes `g` look better than it is and distorts coverage and width exactly in the region the study cares about (small n, flexible g).
- `forest` (1596), `ballots` (1027 labeled) cannot supply n=5000 distinct records, and sampling 5000 from 1596 atoms makes a discrete population.
- Better:
  - draw L and U without replacement, disjoint, with n+N below a fraction of the pool, and report the finite-population conservativeness;
  - or fit a semiparametric generator (smoothed joint of (Y,f)) and sample from it with known truth, and label the real-data runs as "pool resampling";
  - restrict n per dataset to what the pool supports.
- Say how ties in discrete f and Y are handled (isotonic and boosting both behave differently on ties). The truth for a quantile of tied or discrete Y needs a stated definition.

### 5. The main quantile claim rests on very few continuous-Y datasets
alphafold, galaxies, forest and census_healthcare have binary Y, so there is no quantile question there. census_education is, by the dataset description, an ordinal education-related quantity, not a continuous one. Real evidence for quantile slack is gene_expression and census_income (plus ties). That is thin for "the slack is a property of the functional".
- Add at least one or two continuous-Y real tables with a fixed predictor trained on a disjoint split: California Housing and/or folktables (the data guide lists them). Also add synthetic cases with a known `P(Y<=t|f)`.
- The pilot's quantile row at q=0.25 on gene_expression is NaN. Say which levels have no slack or no baseline and why.
- Non-quantile nonlinear functionals are named ("and other non-linear functionals") but only quantiles are planned. Either narrow the claim to quantiles and OLS/logistic, or add one more (e.g. a CDF value, or a variance).

### 6. Separate where a gain comes from
Width differences can come from four sources that the Brief mixes:
1. the control (efficiency: the calibrated `g`);
2. pooling the labeled f's;
3. the interval construction (z vs t/studentised/bootstrap/test-inversion; `ppi-python` uses a z-interval);
4. the variance estimator under cross-fitting.
- An ablation ladder PPI → PPI++ → +pooling → +calibrated g → +safeguard control → +t/bootstrap makes the claim "what is the source of slack" checkable and is the paper's likely main table.
- Interval-construction slack is a legitimate answer to the objective ("can the interval still be shortened at the same coverage?") and the Brief currently looks at the estimator only. At n=50-200 with binary or rare-event Y it may be the largest effect.

### 7. Validity details that decide whether coverage holds at small n
- Cross-fitted estimator: the U-term must use the same fold-wise `g_{-k}` average as the L-term (otherwise there is a bias term). The variance has to account for dependence between folds. State the variance estimator you use and test it by simulation. Naive residual variance after cross-fitting usually under-covers at small n.
- For quantile test inversion, `g_t` is needed on a grid of t. Fitting separate classifiers at each t can give non-monotone `g_t`. Isotonic distributional regression of Y on f is a tuning-free, monotone-in-(f,t) one-dimensional conditional-CDF estimator that fits the setting; otherwise state the model and the grid.
- The "cost K/n" model is parametric. For a nonparametric `g` the estimation cost scales with the rate of the estimator (e.g. n^(-2/3) for isotonic), not K/n. Present the model as a prediction to be tested against the simulations, with the crossover n* reported with an interval.
- "Compare widths only among intervals that cover" conditions on an outcome. Prefer comparing the widths of intervals at matched empirical coverage, or report mean width together with coverage and an interval score, so a method that undercovers cannot look better or be dropped silently.
- Optimality wording: the floor is a semiparametric efficiency bound (regular estimators, iid, MCAR, joint law of (Y,f) unrestricted). It is not a bound on all valid intervals at finite n. State this in the claim.

### 8. Smaller points
- Add the Brief's "oracle floor" at finite (n, N): `Var(psi-g*)/n + Var(g*)/(n+N)`, so the line in the plots is the right one for the plotted n.
- The WSR betting interval needs bounded Y. It is a reference for binary or bounded sets only.
- Registered unknowns that need an answer before the plan is final: which Y is used in `census_education` and `alphafold`; how `plankton` (distribution shift between L and U) is handled. PPI's validity assumes the same law for L and U, so plankton is a coverage-failure case to report, not a no-gain case.
- The wording "PPI++ is exact for binary f" holds for the mean when `E[Y|f]` is affine in f, which is true for a two-valued f; a three-valued ballots f is not covered by that argument.

## Verdict
The idea is sound and worth running; its main risks are baseline definitions (1), a missed finite-N effect for the mean (2), positioning against cross-PPI (3), and a resampling design that can invalidate the coverage results (4). None needs to narrow the study; items 2, 5, 6 widen it.
