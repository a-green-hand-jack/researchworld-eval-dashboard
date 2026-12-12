# Known-truth check of analysis/pass1.py (analysis/synth_check.py, 20 replicates x 3 truths, 300 bootstrap reps each)
Synthetic runs.csv drawn from the generative model (P(D)=sigma((ln d - a - beta ln n)/w); random-label capacity M(d)=exp(c) d^gamma), same grid/seeds as Tier 1; pass1 run unchanged.

| gamma | true r=beta*gamma | mean r_hat | sd r_hat | 95% CI coverage of r | coverage of beta | mean CI half-width (r) | P(CI excludes r=1) |
|---|---|---|---|---|---|---|---|
| 1.0 | 0.5 | 0.498 | 0.117 | 0.80 | 0.80 | 0.19 | 1.00 |
| 1.0 | 1.0 | 1.035 | 0.121 | 0.90 | 0.90 | 0.22 | 0.10 |
| 1.5 | 1.0 | 1.030 | 0.181 | 0.90 | 0.90 | 0.30 | 0.10 |

Rerun with the final pipeline (M-bracket estimator of the capacity; job-8e54b08509, 20 replicates per truth; supersedes the earlier table, in which only the coverage entries differed by one replicate or two).
Reading: no detectable bias in r_hat (<= +0.035). Percentile-bootstrap CIs are somewhat liberal (coverage 0.80-0.90 at 20 reps, MC s.e. ~0.05-0.09), so the paper's intervals are described as approximate; the false-exclusion rate of r=1 under truth r=1 is 0.10, not 0.05. r=0.5 vs 1 is separated in every replicate.
