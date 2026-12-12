# Review 2 of the idea (Brief rev 2, idea-repo e3f14ce / wiki 0b79457)

All eight points of review 1 are taken up in the Brief, in the form I asked for (baseline definitions, pooling arm with finite-(n,N) floor, cross-PPI as nearest relative and arm, disjoint resampling, thin-continuous-Y remedy, ablation ladder, validity details, plankton as failure case). No open objection against the idea.

Remaining points (for the plan, not blocking the idea):
1. Scope vs budget (one week, CPU): the Brief now has ~7 arms x mean/CDF/quantile/OLS/logistic x 9+ datasets x 7 n x >=1000 reps. Priority should be stated in the outline: (a) mean + quantile/CDF on gene_expression, census_income, one extra continuous-Y set and synthetic, full ladder; (b) the rest as secondary tables, marked "not run" if not run.
2. "Matched coverage (calibrate the nominal level)" needs the truth, so it is an oracle diagnostic, not a procedure: label it as such and keep raw coverage and interval score as the primary reading.
3. For quantiles, ladder rows need a stated common grid/interval rule (package returns min/max of the non-rejected grid; state how non-contiguous acceptance sets are treated for every arm).
4. The theory claim (floor, gap = calibration + pooling) is checkable in closed form: the outline should carry a figure of predicted vs simulated width ratio, since that is what turns the study from a benchmark into a result.
