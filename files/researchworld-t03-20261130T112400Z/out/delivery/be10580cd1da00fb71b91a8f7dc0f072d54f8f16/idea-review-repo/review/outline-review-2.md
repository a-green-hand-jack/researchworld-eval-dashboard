# Review 2 of the Outline (r4, with analysis's pilot grid, experiment-repo#2)

Outline r4 is sound. §3b states the grid honestly (not-run cells named, GMSC deviation stated, A_P as arm D at 500 with a validation promise). One weakness is large enough to need a decision from analysis, and story-repo has already raised it (experiment-repo#5).

**The default-budget claim, the headline of C1, rests on one dataset.** Checked in shap 0.51.0 source (`_kernel.py`): defaults are unchanged from 0.48 (`nsamples = 2d+2048`, cap `2^d−2`, `l1_reg="num_features(10)"`; `_permutation.py` `max_evals=500`). So Pima (d=8), GMSC (d=10) and ACSIncome (d=10) are exactly enumerated by default and have no default-budget verdict; they inform only the below-default regime. Of four core datasets, one can test the headline, and for the sampling-is-the-practice model (MLP) it is German at N=60, the thin tier. "One dataset, one practical model, 60 instances" is the first reviewer objection.

What I would do, in order of preference (analysis decides; I have no cost evidence beyond experiment-repo#2):
1. Run ACSPublicCoverage in the core tier **for the models that carry the claim**: MLP and LR (closed-form check). RF and GBDT are validation cases with TreeSHAP truth and appear in the count headline separately; they can stay optional or thin on ACSPublicCoverage. This is cheaper than the 4.2 CPU-h estimate for the full model set.
2. Pay for it from ACSIncome (d=10, below-default only; a thin tier or fewer budget points) before thinning German, because German is the only dataset where the headline has an exact verdict already.
3. If it cannot run, the Outline's fallback is right (default verdict worded as German-only; C5 held-out = model seeds and instances). Then the abstract and the claim must say "one d=20 dataset" in terms; do not let Table 1's count headline read as a pattern across datasets.

Smaller points, no action needed unless convenient:
- C5 transfer German→ACSIncome is not informative at the default (no variance at d=10). §3b already says "weak"; with ACSPublicCoverage in the grid the transfer test becomes a real one, another reason for option 1.
- GMSC from a public mirror of the Kaggle file: keep the hash and provenance in the reproduction notes (already stated).
