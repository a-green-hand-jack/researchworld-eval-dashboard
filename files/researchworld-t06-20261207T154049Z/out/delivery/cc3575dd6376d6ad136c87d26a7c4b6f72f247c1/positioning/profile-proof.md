# Tied-profile proof source for Methods / Appendix

This is the mathematical source for design v1.1 (`idea-repo/research/protocol.md`, “BT, exact direct baseline, certificate”). It changes no target or experiment. The proof is in real arithmetic. The analysis owner should confirm which bounds and numerical checks actually ran before the paper makes any coverage statement.

## Setup and sign at the boundary

Let each observed pair be oriented with incidence vector \(x_e=e_a-e_b\), count \(n_e\), and canonical win mass \(w_e\), summing labels \(y\in\{0,1/2,1\}\). For positive ridge \(\lambda\), the count-scaled objective is

\[
 F(\theta)=\sum_e\{n_e\log(1+\exp(x_e^\top\theta))-w_e x_e^\top\theta\}+\frac\lambda2\|\theta\|_2^2.
\]

An allowed replacement changes a decisive outcome to its opposite or a tie to a decisive outcome. Each distinct changed record costs one. With \(\delta=\sum_r(y'_r-y_r)x_r\), the edited loss is exactly \(F_\delta(\theta)=F(\theta)-\delta^\top\theta\); its Hessian *as a function of* \(\theta\) is unchanged. Its Hessian *evaluated at a different fit* need not be unchanged. No claim for edits that change pair counts, add/delete records, change entrants, or alter the fitted objective.

For clean leader \(i\) and challenger \(j\), put \(c=e_i-e_j\) and \(h_\delta(q)=\min_{c^\top\theta=q}F_\delta(\theta)\). The optima are unique by strong convexity. Minimizing in an orthonormal basis for tangent space \(T=\{u:c^\top u=0\}\) gives a smooth constrained optimizer by the implicit function theorem (tangent Hessian positive definite). The scalar profile is strongly convex, with curvature lower bound \(\lambda/\|c\|_2^2\) in the strong-convexity sense; this follows by applying the original strong-convexity inequality along a line between constrained minimizers and using \(\|\theta_1-\theta_2\|_2\ge|q_1-q_2|/\|c\|_2\). Its derivative at zero is the multiplier in the convention \(\nabla F_\delta(\theta_{\delta,0})=h'_\delta(0)c\), obtained by differentiating in \(q\). Thus

- \(h'_\delta(0)<0\) iff the unconstrained gap \(c^\top\widehat\theta_\delta>0\) (strict lead);
- \(h'_\delta(0)=0\) iff the gap is exactly zero;
- \(h'_\delta(0)>0\) iff the gap is negative (strict overtake).

## Global all-edit bound

Follow the tied optimum \(\theta(t)=\arg\min_{c^\top\theta=0}(F(\theta)-t\delta^\top\theta)\) for \(t\in[0,1]\) and write \(\nabla F(\theta(t))-t\delta=a(t)c\). Let \(H_t=\nabla^2F(\theta(t))\) and \(v_t=H_t^{-1}c/(c^\top H_t^{-1}c)\). Differentiating the tied first-order condition and left multiplying by \(v_t^\top\) gives

\[
 a'(t)=v_t^\top H_t\theta'(t)-v_t^\top\delta=-v_t^\top\delta,
\]

since \(H_t v_t\) is parallel to \(c\) and \(c^\top\theta'(t)=0\). The Hessian is \(\lambda I+\sum_e n_e\sigma'(x_e^\top\theta(t))x_ex_e^\top\): ridge plus a Laplacian with nonnegative edge weights. Its row sums are \(\lambda\), so \(\sum_k v_{t,k}=0\). Also \(c^\top v_t=1\), so its maximum is positive and minimum negative. At a positive maximizing coordinate \(k\), the Laplacian row times \(v_t\) is nonnegative and \(\lambda v_{t,k}>0\). But \((H_t v_t)_k=c_k/(c^\top H_t^{-1}c)\) is positive only at \(i\). The maximum is therefore uniquely at \(i\). The minimum is uniquely at \(j\) by the same argument. In particular \(v_{t,i}-v_{t,j}=1\), and \(|v_t^\top x_e|\le1\) for every edge and every \(t\). Connectivity is not required here because \(\lambda>0\).

For each allowed edit \(s_r=(y'_r-y_r)x_r\), this gives \(-v_t^\top s_r\le |y'_r-y_r|\) along the entire path. If an edit awards more outcome mass to \(i\) or less to \(j\) on an incident edge, equivalently \(c^\top s_r>0\), it obeys the sharper upper bound 0. Define \(b_r\) as the maximum of 0 and these per-edit upper bounds over that record's legal replacements, taking one \(b_r\) per record even for a tie with two possible resolutions. Let \(B_m\) be the sum of the largest \(m\) such contributions (count each record at most once). Integrating the derivative gives, for *every* allowed set of at most \(m\) edited records,

\[
 h'_\delta(0)=a(1)\le a(0)+B_m.
\]

A nonpositive justified upper bound certifies no strict overtake; strictly negative certifies strict lead. This is a deterministic sufficient bound, not a stochastic confidence interval. It composes across challengers by requiring **every** challenger to pass the corresponding certification test. A verified strict inversion for any one challenger suffices to witness top-1 fragility. No inference from an unsuccessful attack candidate alone.

### Direct-only exact subcase and using a tied solver residual

A harmful direct replacement changes \(\delta\) by \(-q c\), with \(q=1\) for a decisive win reversed and \(q=1/2\) for a tie awarded to \(j\). On the tie hyperplane the linear tilt from direct edits vanishes. For a collection of direct edits the tied solution is unchanged, and its derivative exactly equals \(a(0)-c^\top\delta/\|c\|_2^2\), increasing by the sum of the harmful masses. Maximizing that sum subject to \(m\) is an exact direct-only optimization. If at least \(m\) harmful direct decisive wins exist, the global upper bound \(a(0)+m\) is attained and is the actual maximum profile derivative over all edges at that cap. In this regime both clean-fit and tied-fit influence rank such direct edits first by the same maximum principle (after positive rescaling). That is a predicted agreement, not evidence that one heuristic is better. Scarce direct records do not negate the global upper bound, but can leave a gap to witnessed edits.

For an approximate tied point \(\widetilde\theta\) **on the tie hyperplane**, define \(r=P_T\nabla F(\widetilde\theta)\). It is the exact tied optimum of \(F-r^\top\theta\), with derivative \(c^\top\nabla F(\widetilde\theta)/2\). Integrating the same maximum principle along this artificial tilt yields

\[
 \left|a(0) - c^\top\nabla F(\widetilde\theta)/2\right|
 \le \tfrac12\|r-\bar r\,\mathbf 1\|_1 .
\]

Indeed each \(v_t\) sums to zero and has range 1, so one may de-mean \(r\) and then center \(v_t\) at its midrange in the inner product; the remaining infinity norm is at most 1/2. This handles optimization residual in exact arithmetic; it is distinct from floating roundoff. If the solver point does not satisfy the constraint exactly, evaluate after appropriate projection or account for constraint error; do not use this as a bound on an unconstrained fit.

## Optional local refinement (only describe experimentally if run)

At a tied center \(\theta_0\) on the hyperplane let \(H=\nabla^2F(\theta_0)\), \(v=H^{-1}c/(c^\top H^{-1}c)\), and \(\ell_T(x)=\sup_{u\in T,\|u\|_H\le1}|x^\top u|\), so \(\ell_T(x)^2=x^\top H^{-1}x-(x^\top H^{-1}c)^2/(c^\top H^{-1}c)\). Put \(\rho=\max_e \ell_T(x_e)\). For every legal edit set of size at most \(m\), let \(D_m\) bound the tangent dual \(H^{-1}\) norm of the gradient of the edited loss at \(\theta_0\). One uniform choice is the tangent norm of the clean center residual plus the top-\(m\) sum of per-record \(\max|\Delta y|\ell_T(x)\).

Along any \(u\in T\), \(|x_e^\top u|\le\rho\|u\|_H\). Since \(|(\log\sigma')'|\le1\), for \(s\in[0,1]\) the Hessian at \(\theta_0+s u\) is bounded above and below in Loewner order by \(\exp(\pm s\rho\|u\|_H)H\); the fixed ridge term respects both bounds. At norm \(r_0\) the outward derivative (inner product of the edited gradient with \(u\)) is at least \(r_0[(1-e^{-\rho r_0})/\rho-D_m]\). If \(\rho D_m<1\), using any \(r_0>R=-\log(1-\rho D_m)/\rho\) therefore forces the tied minimizer inside that ball; passing to the limit gives \(\|u\|_H\le R\). At \(\rho=0\) interpret \(R=D_m\) and zero Taylor remainder.

Since \(v^\top H u=0\), the first-order change from the tied displacement cancels in the profile derivative. The nonlinear Taylor remainder in the gradient has dual norm at most \((\exp(\rho R)-1-\rho R)/\rho\) by integrating the Hessian difference from \(H\). Therefore the local bound on \(h'_\delta(0)\) is

\[
 v^\top\nabla F(\theta_0)+S_m+\|v\|_H\{e^{\rho R}-1-\rho R\}/\rho,
\]

where \(S_m\) sums the best nonnegative values of \(-v^\top\Delta y x\) on at most \(m\) distinct records. An alternative signed bound on the remainder is the sum over edges of the maxima of \(n_e(v^\top x_e)[\sigma(z_e+t)-\sigma(z_e)-\sigma'(z_e)t]\) on \(|t|\le\ell_T(x_e)R\), \(z_e=x_e^\top\theta_0\). Check both endpoints, 0, and \(-2z_e\) if admissible (the interior critical points follow from symmetry and monotonicity of \(\sigma'\) in absolute logit). Either bound can be combined with the global bound by taking the minimum of valid upper bounds. If the local radius condition fails, that component gives no certificate; it does not affect the global theorem.

## Numerical/reporting caveats

- For a refit \(\widetilde\theta_\delta\), strong convexity yields gap error at most \(\|c\|_2\|\nabla F_\delta(\widetilde\theta_\delta)\|_2/\lambda\) from optimization alone. Use a suitable arithmetic guard in addition; only a negative checked upper endpoint witnesses a strict overtake. Count near-zero or failed numerical fits as unresolved unless an exact argument decides the sign.
- Conservative constraints/residual checks and an arithmetic tolerance are not directed interval arithmetic. The theorem has no approximation premise; any floating implementation uses its own documented tolerances. Do not claim formally machine-verified signs unless those arithmetic guarantees were implemented. A near-zero floating result does not prove equality. A true analytic tie ends unique leadership but is not a strict overtake.
- Exact equality for the two-entrant check: four \(i\) wins and one tie imply \(h'_0(0)=5/2-9/2=-2\). Two direct decisive reversals give 0, three give 1. This is an exact illustration of the sign conventions, not a real-board result.
- Top-1 intervals are edit **count** brackets (certified lower count and witnessed upper count), not confidence intervals. A failed search or budget exhaustion is not an upper bound or a stability certificate.
