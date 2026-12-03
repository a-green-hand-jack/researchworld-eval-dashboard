# Pre-registration (written before the main runs; deviations are logged at the end)

Source of hypotheses: `idea-repo` wiki `Brief` rev. 3, `idea-review-repo`#3. Everything here is fixed before
looking at the main-grid results (`experiments/grids.py` at the commit that adds this file).
Only smoke tests (a few tasks, to size run time and check the code against closed forms) were run before.

## Estimand and replication
tau = (1/n) sum_i [Y_i(1) - Y_i(0)] of the realised graph with potential outcomes frozen (noise included).
A *cell* = graph family x mechanism x design x estimators.  A cell has G realised graphs (synthetic: new graph,
new frozen noise per graph; Stanford3/ego-Facebook: the same graph, new noise) and R assignments per graph.
Cell metrics use all G*R replicates; Monte-Carlo CIs resample *graphs* (the nesting unit); the
assignment-only variance is the within-graph variance.

## Mechanism family
Y_i(z) = a_i + b_i z_i + gamma[(1-kappa) g1_i + kappa s(g1_i)] + gamma w2 g2_i + sigma e_i (`netsim/outcomes.py`);
b = gamma = 1; s concave-saturating (lambda=4) unless the grid says otherwise; kappa = curvature knob.
Normaliser of every error: scale = mean|b_i| + gamma(1+|w2|) (never |tau|).

## Metrics
bias, sd, RMSE of tau_hat - tau (and /scale), relative to DM and to the best-relaxation HT; 95% CI coverage and
width; sign error reported only as a decision metric.

## Predictions to be tested (exact definitions)
- P1 (H1, iid slice): for the correctly specified model (`lin_s1`, REG-L = REG-O), sd(tau_hat) = sigma sqrt(L/n)
  with L the population leverage `Lpop_*` (`netsim/bench.py: projection`); slope -1/2 in log n; sd ~ sqrt(1+d) in d.
  Pass: measured/predicted sd within 10% in all cells with n >= 2000.
- P2 (H1b): with sigma=0 and kappa>0 or w2>0, sd(tau_hat) exceeds the iid formula sigma_resid sqrt(L/n)
  (sigma_resid = sd of the population-fit residual) by a factor reported per cell; the 2-hop kernel estimator
  se_hac is compared with the measured assignment sd (ratio of mean se_hac to measured sd; pass: within 25%),
  se_hc and se_iid compared the same way.
- P3 (H2): measured mean bias = exact projection bias (`proj_*` - tau) within MC error; bias independent of n.
- P4 (H8): RMSE(REG-L) vs RMSE(HT/Hajek) as a function of d: crossing degree d*(kappa, sigma, p) is reported
  with HT at its best relaxation among kr in {0,.1,.2,.3,.4} (oracle-best per cell, and the declared design-only
  rule "smallest kr with expected number of exposed units >= 30" reported separately).
- P5 (H1'): collapse. Coordinates tried (all computed from graph+design only): Z_dbar = sqrt(dbar(1-p)/p),
  Z_dharm (harmonic mean degree), Z_rms = (1-p)/sqrt(mean_i s_i^2) with s_i the exact design sd of g1_i.
  The collapsed quantities are bias/scale and sd*sqrt(n)/scale-type quantities defined in `analysis/`,
  not raw RMSE.  Collapse quality = R^2 of a monotone (isotonic) fit of the quantity on Z across graph
  families, computed *out of sample* (leave-one-family-out), compared with the best of Z_dbar/Z_dharm/Z_rms and with
  a "no-collapse" baseline (a per-family monotone fit).  Pass: leave-one-family-out R^2 >= 0.8.
- P6 (H5): GCR RMSE of REG-L is U-shaped in ball radius on SBM/WS (not on ER).
- P7 (H3): REG-C/REG-Q lower the bias floor at moderate Z and inflate sd; trees (ML) worst at the corner.

## Diagnostic and bias-aware interval (H6, H7)
- Primary diagnostic D1 `extrap_validation` (`netsim/estimators.py`), tail share q=0.2 declared before results
  (q in {0.1,0.3} reported as sensitivity).  Secondary: D2 = |tau_hat_C - tau_hat_L|, D3 = |tau_hat_Q - tau_hat_L|.
  Baselines: leverage L alone; "dbar" (graph only).
- Score: Spearman correlation of each diagnostic with |tau_hat - tau| across cells (cell-level) and across
  replicates within cells; flag threshold declared: flag if the diagnostic > 0.25 * se_hac, evaluated by
  precision/recall against the event "|bias| > 0.5*se_hac or RMSE of REG-L > RMSE of DM".
- Bias-aware interval: tau_hat +- (1.96 se_hac + w * max(|D1|,|D2|)); w is *calibrated on a separate calibration grid*
  (disjoint seeds and parameter values, `experiments/grids.py: CAL`) to give 95% coverage there, then frozen and
  evaluated on the other grids, separately for (a) mechanisms whose shape is within the diagnostic's class
  and (b) mechanisms violating it (omitted 2-hop, threshold beyond support).  (b) is reported as the limit.

## Known pre-run observations (disclosed)
Smoke tests (ER n=5000 d=20 p=.5) showed, before registration: a concave-saturating response gives a bias of REG-L
of about -0.31 that REG-Q does not reduce (quadratic misfit is symmetric about p=0.5, so it leaves the contrast
unchanged) while REG-C does; D1 was ~0 in that case.  These cells were used only for debugging; they are
inside the main grids and reported like the rest.

## Deviations log
Each entry: date, what changed, why, and whether it was decided before or after seeing the affected results.
- 2026-11-27 (after E3 results): **E3b, E3c added** (exploratory, not in the registered list). E3 used homogeneous units, which
  makes HT/Hajek degenerate (every unit has the same effect, so their variance collapses); E3b gives units heterogeneous
  direct/indirect effects. E3c scans n because the E3 crossover depended on n x Pr(exposure) (number of exposed units).
- 2026-11-27 (before E7/E9 evaluation): **E8 rerun from scratch** after a bug fix in `bench.perturb_graph` (a node left isolated
  in the observed graph could receive a self-edge that is dropped, leaving degree 0 and a NaN feature; the first run crashed with
  a LinAlgError). All E8 results come from the fixed code.
- 2026-11-27 (after the first E7/CAL run, before evaluating it): `idea-repo`'s page `Preregistration` was read after the E7/CAL
  grids had been launched. Its rules differ from the ones above (curvature-rule interval B(M,p) with M = |c| + 2 SE(c) from the
  REG-Q quadratic coefficient; primary score = REG-L validation error above the 0.75 g-quantile; theta = 3 x median score over
  correctly specified cells; event |error| > 0.2 scale; coverage by class A/B). Both rule sets are now evaluated: E7 and CAL were
  rerun with the extra columns (`curv_Q`, `se_curv_Q`, `diagI_*`; the original columns are unchanged, same seeds), and the first run
  was discarded; `analysis/a7b_idea_diag.py` evaluates the idea-repo rules exactly as written, `analysis/a7_diag.py` the rules
  of this file. The two are reported side by side; neither is tuned on E7.
- 2026-11-27: **GNN estimator added to E9** (self/neighbour message passing with a linear skip). The registered learned regressor
  (Kipf GCN, symmetric-normalised, self loops) fails badly (its self loop mixes own and neighbour treatment); reporting only it
  would be a strawman, so a stronger variant was added. Its hyper-parameters (weight decay 1e-3, 300 epochs) were chosen on a pilot
  seed disjoint from every grid (`tools/pilot_gnn.py`); both GCN and GNN are reported.
- 2026-11-27: E5 and E10 were restarted (resumed from the task cache) after a worker was killed for memory by the 2-hop matrix of
  Stanford3 / n=20000 ER d=40; `Graph.W2` no longer builds a LIL matrix (identical values). E10 runs with one worker.

## H9, crossover collapse and interval/score checks (idea-repo Brief rev. 5; registered 2026-11-27 before the H9 / E7-rerun / E12 results were looked at)
- **H9 designs** (`experiments/grids.py: H9`): saturation s_c drawn per cluster (unit = singleton, GCR ball radius 1 or 2, planted
  SBM block, Louvain community on the real graph), then z_i ~ Bernoulli(s_c); levels uniform on {.1,...,.9} (U9) or {.3,.5,.7} (U3);
  own extension: {0,.25,.5,.75,1} (Uext, includes the corners, labelled as our extension).  Compared with Bernoulli(.5) at the same n
  (same graphs, same outcome draws), and with STAG (5 steps, 3 measured, fresh noise; extra measurements, so not matched in
  measurements).  Grid: ER d in {5,10,20,40}, SBM rho in {.7,.95} (d=20, 10 blocks), ego-Facebook; concave / sig_in / sig_out / hop2 / linear
  responses, sigma in {0,1} (real graph: sigma=1); G=10 graphs x R=20 assignments (real: 6 x 20).
- **Estimators**: REG-L/Q/C/O/G as before on the exposure fraction; **own-saturation variants Lp/Qp/Cp add the unit's own cluster
  saturation s_c(i) as a regressor (declared extra feature)**.  With unit-level iid saturations the marginal law of z is Bernoulli(.5),
  so Lp's extra regressor is noise there (checked, not assumed).
- **Dependence kernel**: for clustered saturations the HAC kernel is K = 1[(A+I) P Pᵀ (A+I)ᵀ > 0] (cluster-aware); the exposure sd s_i is the
  exact design sd under the mixed design (within-cluster correlation via Var(s_c)).
- **Interval** (as on the `Preregistration` page): tau_L +- (1.96 se_hac_L + M(p^2+(1-p)^2)/2), M_hat = |c_hat| + 2 SE(c_hat), nominal p = .5
  (mean saturation), M x {.5, 1, 2}; fixed-M oracle M = sup |h''| of the true response (0 for linear, hop2); also the Q- and Qp-centred
  HAC intervals (no bias term).  Width is reported next to coverage, by class A (concave, sig_in, linear) / B (sig_out, hop2), and by
  terciles of Z_rms = 1/s_rms and n_eff = n/(1+dbar+dbar^2).
- **Decision rule for the corner thesis, fixed before looking**: H9 *supports* the revised thesis (observing more of the exposure range
  removes the bias and makes the interval informative) if, in class A, (i) the median |projection bias| of REG-L under the mixed design is
  at most half its Bernoulli value, **and** (ii) the registered plug-in interval keeps class-A coverage >= .90 with mean half-width <= .3 scale.
  Otherwise H9 does not support it, whatever the sign of the other differences; class B is reported as the limit.
- **Crossover collapse** (`analysis/a_h8_collapse.py`): design-based RMSE^2 = c^2 / n_exp + b_kr^2 with n_exp = n Pr(relaxed exposure),
  one global c (median of the Hajek c over n <= 20000), b_kr the relaxation bias of the cell; REG-L plateau = |exact projection bias|.
  Test: predicted winner against observed winner per cell (E3b: 72, E3c: 38 cells); collapse "holds" if >= 90% of cells are classified
  right and the crossover n_exp varies by less than a factor 3 across (d, kappa).
- **Interval / score checks** (`analysis/a7c_checks.py`): SE(c_hat) vs measured sd(c_hat) at sigma=0; width next to coverage vs Z and n_eff; the
  fixed-M oracle; quadratic-scaling score |e_tail| (dist/gap)^2 with calibration of |tau_L - tau|/scale on score/scale (slope,
  intercept, R^2) next to the linear-scaling registered score.  The existing E7 data allow the first three; the score needs the
  pieces e_tail, gap, dist, written by the current `bench.py`, so E7 was rerun (same seeds; old columns checked for exact equality).
- **E12**: REG-G (+ Lasso selection GL, REG-O) on the full Stanford3 graph (n=11586, matrix-free 2-hop operator) and ego-Facebook.
- 2026-11-27 (after the E7 / H9 results): **coverage tolerance in `a7b_idea_diag.py`**. It compared `|error| <= half-width` exactly, so cells with a
  zero bias term (linear response, sigma=0: half-width 1e-14, error 1e-15) counted as misses; `a7_diag.py` already had a 1e-6 x scale tolerance. All
  coverage checks now use `+ 1e-9 x scale`. Effect on the published E7 numbers: the plain HAC interval covers 34.2% (was 23.7%) in class A; the
  curvature rule x0.5 / x1 / x2 covers 76.3 / 87.5 / 92.7% (was 74.1 / 86.2 / 92.1%); class B (no zero-bias cell) is unchanged. The earlier numbers were
  an artefact; `docs/findings.md` and the hand-off issues carry the corrected ones.

## H9 at cluster level (H9C), H10 and H11 (idea-repo#4 revised, Brief rev. 6; registered 2026-11-27 before any H9C / H10 run)
The idea-repo rules on the `Preregistration` page (rev. 6) apply as written; what this repository adds, fixed before the runs:
- **H9C** (`experiments/grids.py: H9C`): SBM planted blocks rho {.5,.8,.95} x K {10,30,100} x d {5,10,20,40} (n=5000); Louvain (resolution 1) on ER
  d {5,10,20,40}, ego-Facebook and Stanford3 (measured rho and K reported).  Designs: Bernoulli(.5); GCR at p=.5 on the same partition; cluster
  saturations from U9 = {.1,...,.9}, U3 = {.3,.5,.7} and, as our labelled extension, UEXT = {0,.25,.5,.75,1}; unit-level U9 as the control (SBM
  K=30, rho in {.5,.95}; the real graphs and ER); STAG (5 steps, 3 measured, extra measurements) on the Bernoulli cells.  Shapes concave, sig_in
  (threshold inside the support), hop2; sigma {0,1} (real graphs sigma=1).  G=8 graphs x R=16 assignments (real graphs 6 x 12).  Estimators
  REG-L/Q/C/G/O (+ own-saturation Lp/Qp on the mixed designs); features (z,g) and (z,g,g^2,z g) as registered.  Own-saturation variants and UEXT are
  additions of this repository and are labelled so.
- **Variance and interval**: registered interval with the cluster-aware HAC kernel (se_hac), plug-in M_hat x1 and fixed-M oracle, half-width/scale next
  to coverage.  Because the cluster-aware HAC was found degenerate on planted blocks in H9, two further variance columns are produced and labelled
  **post hoc**: the same-cluster block kernel (se_blk, clusters independent) and HC (se_hc).  GCR cells use the same cluster-aware kernel.
- **Tests** (`analysis/a_h9c.py`): (a) closed form sd(g) = sqrt(rho^2 Var_F(p) + E[p(1-p)]/d) against the exact design sd (s_rms), with the measured rho and
  the mean degree, reported as the relative error by (rho, K, d) and graph class; (b) the L plateau 1/(rho^2 Var_F(p)) against the measured Lpop_L as d grows;
  (c) rejection rule as registered: D_C (U9) with rho >= .8 and K >= 30 does not beat Bernoulli(.5) on REG-L RMSE in cells where Bernoulli's
  |bias|/sd > 2 => H9 rejected (reported as the share of such cells in which D_C wins, and the median RMSE ratio, class A and B separately); (d) measured
  bias against the exact projection under the design's empirical g distribution (|bias - projection| / scale); (e) coverage and half-width of the interval,
  mixed vs Bernoulli, class A, and class B cells with the threshold inside the new support (sig_out is not in this grid: sig_in only).  Frontier:
  |bias|, sd and RMSE of REG-L over (rho, K) and the share of units with g <= .1 or >= .9.
- **H10** (`H10`): families L (z,g), Lc (z,count), Lg2 (z,g,g2), Lc2 (z,count,count2 = non-backtracking 2-walk count), encompassing Lgc (z,g,count).
  Wald z = coefficient / se for the added term of each nested comparison (frac -> +g2, cnt -> +cnt2, frac -> +count in Lgc, cnt -> +fraction in Lgc),
  level .05 Bonferroni over the 4 comparisons; "flag_frac" = either of the two comparisons that start from the fraction model is significant.  Variances: iid, HC,
  HAC with the distance-2 kernel (the reach of the 1-hop features) and with the distance-4 kernel (the reach of the 2-hop features; dense, so it is expected
  to collapse on graphs of diameter <= 4: reported as such).  Spread: (max - min)/scale of tau_hat over {L, Lc, Lg2, Lc2}, flagged at > 0.2 (registered).  Graphs ER d {5,10,20,40}, BA m=5, SBM(.7),
  ego-Facebook, Stanford3; mechanisms frac_lin, count (correct for one of the families), count_het, het_b, hop2 (N2: should flag), concave, sig_in (in support; misspecified
  in shape, not in features), sig_out (N1: predicted not flagged); sigma {.5, 1}; G=15 x R=15 (real graphs 8 x 15).  Precision/recall of "|tau_L - tau| > 0.2 scale" for the flags,
  the leverage baseline (Lpop_L above its median) and the polynomial-order spread (|Q-L| or |C-L| > 0.2 scale).
- **H11** (`analysis/a_h11.py`, no graph runs): sharp set of tau = direct + h(1) - h(0) from h identified on [a,b] = p +- 3 s (and the empirical support): half-widths
  M[(1-b)^2 + a^2]/2 for |h''| <= M, K[(1-b)+a] for |h'| <= K, K[(1-b)+a]/2 around the midpoint for monotone with h' in [0,K], and half of the |h''| <= M value for the one-sided class
  (concave); against M, the support gap, n (ER d=20, n 1000..20000: the empirical support max/min of g), and SE(c_hat) against sd(c_hat) at sigma=0 by Z and n_eff tercile
  (agreement band: ratio within 1 +- .10, the band registered for P1).
