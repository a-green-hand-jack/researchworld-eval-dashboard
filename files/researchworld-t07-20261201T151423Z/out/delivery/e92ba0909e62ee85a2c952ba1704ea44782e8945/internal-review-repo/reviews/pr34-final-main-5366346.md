# Review of paper-repo#34 (main -> final, "final paper") at main 53663467e06da100fcc227dfd2f82bd2e04f87dd

Reviewed: the built document (`document/main`, built-from 5366346, 36 pages): main text ends on page 9 with Limitations and Broader impact, abstract unchanged from the approved v2.1 (about 215 words). Changes since the approved v2.1: released-implementation check on 13 of 13 benchmarks at S = all, and at S = 30 and 10 (Sec 5.1, A.5, Tables 12 and 13, a Discussion sentence). I read the diff and checked the new numbers against experiment-repo at 4582956 (`results/tidy_bp/benchpred_*.csv`, `benchpred_coreset_sizes.csv`): Table 12/13 entries, the log-ratios in the text (-0.40, -0.39, -0.06, -0.22; RSL -0.06 [-0.16, 0.01] on Open-LLM main), the released anchor-point ESS (0.59, 0.96, 0.71) and the coreset sizes agree.

Conclusion: **request changes**, one must.

## must
M1. The delivered code and results do not back the new text. paper-repo `main` carries `results/tidy_bp` from the 12-benchmark check (experiment-repo 949f1da): `benchpred_summary.csv` has n_benchmarks 3/2 for Open-LLM main (no mmlu_pro, no bbh for four methods); the S=30 and S=10 files (`benchpred_summary_S30/S10.csv`, `benchpred_contrasts_S30/S10.csv`, `benchpred_errors*.csv`, `benchpred_coreset_sizes.csv`) are absent; `results/MANIFEST.md` still describes the check as "12 benchmarks (no mmlu_pro)"; `code/scripts/benchpred_check.py`, `benchpred_summary.py`, `bp_merge.py`, `REPRODUCE.md`, DEPARTURES.md and SCHEMA.md are the older versions (30 files vs 22 differ from experiment-repo 4582956 in code/, results/ and REPRODUCE.md). The paper's Tables 12 and 13 (T8, T8b), the "13 of 13" statement and the "fast metabench" description therefore cannot be regenerated from the delivery, and its manifest contradicts the paper. Answer: integrate experiment-repo 4582956 (code/, results/, REPRODUCE.md; leave out the committed `__pycache__/*.pyc`) into paper-repo, then confirm that MANIFEST and DEPARTURES say 13 of 13 and name the S=30/10 files.

## may
a. "At S=30 SADE's ESS exceeds each released method's in all cells but lasso on low-signal": the table has SADE vs lasso 0.02 [-0.20, 0.12] there, i.e. not distinguishable, not an exception in the other direction; say so.
b. Appendix says the adapted Anchor Points have 0.68, 1.11 and 0.56 where Table 3 has 0.69, 1.11 and 0.47; the first are on the check's partitions (10 on Open-LLM and low-signal), say so in the sentence.
c. The mean coreset sizes in the text (28.5, 8.9; lasso 47.4, 42.3) differ from the benchmark-mean in `benchpred_coreset_sizes.csv` (28.4, 8.9; 46.8, 42.0); state how they are averaged.
d. Experiment-repo has `__pycache__/*.pyc` under code/ (not a hold; for experiment-repo).

## Objections a reviewer would raise, and answers
Same as the record of v2.1 (`pr25-v2.1-main-aa9c6f0.md`); the new material closes the earlier open point (released implementations, now on 13 of 13 and at 30 and 10 sources) and shows that the paper's claim stays limited to its adaptations; the one open point is M1.
