# Known-density evidence (separate from fitted-policy inference)

`paper-repo:analysis/results/oracle/` holds the immutable result of the six-world known-density job (including SHA-256 completion manifest). Figures and manuscript should use the independent fine results (`n_per_measure_face=4194304`), not the earlier comparison stream (`262144`) as their main estimate. These are independent i.i.d. draws from each face-conditional joint law and separately from the fixed reference-input × uniform-face-volume law. Burden is priced with equal face weights. The shared comparator uses one deterministic threshold on the true joint face/shape score; the free-face comparator independently chooses each face's slice. Neither estimate is a finite fitted-policy result.

At design/evaluation radius `.30`, the gap is **shared-cutoff minus free-face burden** at a common robust coverage requirement, not at nominal calibration. Fine-stream estimates and simultaneous numerical integration brackets (fraction of whole-roster burden):

| World | Requirement .90: gap [lower, upper] | Requirement .92: gap [lower, upper] |
|---|---:|---:|
| Weak, diffuse | .07504 [.07094, .07913] | .07284 [.06838, .07730] |
| Weak, concentrated | .05634 [.05305, .05964] | .05361 [.05001, .05722] |
| Strong, diffuse | .04193 [.03707, .04684] | .05499 [.05026, .05978] |
| Strong, concentrated | .02952 [.02594, .03314] | .03454 [.02986, .03918] |
| Misspecified, diffuse | .09702 [.09224, .10178] | .09301 [.08787, .09817] |
| Misspecified, concentrated | .08610 [.08220, .08999] | .08143 [.07715, .08571] |

All 12 brackets exclude zero and also exclude gaps below `.02`, so the sign and a material population opportunity are resolved at both focal requirements in all six worlds. **None** attains the prespecified numerical width goal `.005`: the widths are `.00658–.01030`. Do not claim that precision on the magnitude, and do not treat the oracle gap as evidence that any fitted policy realizes it. The simultaneous fine CDF error bound is `.00097446` per face/law. Each of the 24 coarse *pessimistically feasible* rule candidates (two families × six worlds × two requirements) passed the independently evaluated fine-stream lower-coverage check. The maximum absolute coarse/fine optimum estimate change among the focal comparisons was `.001303`; this agreement is descriptive and does not replace the certified bracket. See `oracle.csv` for point/feasibility-solution coverage and slack; `oracle_gap.csv` for the gap brackets; `oracle_validation.csv` for independent rule checks. For the special two-face analytic check see `analytic_check.csv`.
EOF