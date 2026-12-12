# Review of experiment-repo#4 (main -> release), head 9835be3067529283a97a7d75fec47353c11a5076

Document read: `document` branch, `main/document.pdf` (built-from 9835be3, 23 pages, main text ends p.9, no undefined refs in the final PDF).

## What I checked against code/results
- Re-ran `code/run_analysis.sh` from `results/raw`: all `paper/tables/*.tex` regenerate unchanged (figures differ only in PDF metadata).
- Recomputed Table 2 means at k=3/5/10 for all selectors from `results/raw/*__family__ft30.csv.gz`: 22.5/20.7/26.3 (medoid/fa_opt/emp) at k=3, 12.4/15.8/15.0 at k=5, 5.3/8.5/10.3 at k=10; heuristics +3/-1/-1 etc. Match the text.
- Oracle and best-selector ranges (29-52% vs 21-42%) match Table 8. Temporal-split numbers (0.50->0.67, 0.71->0.67) match `oll__{family,temporal}__main`.
- `run_experiment.py`: standardisation, factor model, rank CV and selectors are fitted on the fold's historical rows only; held-out developers grouped by prefix; targets excluded from candidates. No leakage found.

## Strengths
Clear question; honest negative/qualified results (heuristics ~ random, model-based vs k-medoids within noise on several matrices, factor model not the best predictor, theory under-predicts real error); fixed-target protocol explained; seeds and cluster bootstrap; full reproduction notes.

## Findings
- must 1 (abstract number): the abstract says k-medoids/greedy design lower MSE "by about 20-28%"; the body (Table 2, Sec. 6) and my recomputation give 21-26% (23/21/26). 28 is not supported by any reported mean. Say 21-26%.
- must 2 (Fig. 3 does not show what text/caption say): caption/Sec. 6.2 say panel (c) shows family, random and temporal splits, but it shows only the random/family RMSE ratio; the temporal-split numbers (0.50->0.67, 0.71->0.67) appear nowhere in a figure or table. MTEB-dense has no bar in (c) with no explanation (no random-split run exists; the text says random split lowers error "on the MTEB and HELM matrices"). Y label of (c) is clipped ("RMSE: random split / family spl"), the legend in (c) and the note in (a) sit on top of data. Either add the temporal result and the dense case or change caption/text, and fix layout.
- must 3 (Fig. 1 legibility): in the HELM Lite and Open LLM LB panels the x tick labels are garbled/overlapping ("3x10^0 6x10^0") and the Open LLM LB panel title is clipped ("test models"). Use plain integer ticks.
- may: Fig. 2 and Fig. 3 are very small at column width (7pt fonts in tiny panels); enlarge.
- may: abstract is long and packed with numbers (~28 lines); a first-time reader would profit from fewer figures and one sentence on what is not shown (mostly embedding-task matrices).
- may: related work lacks the psychometric/IRT and computerized-adaptive-testing line of efficient evaluation (relevant to the adaptivity result, Prop. 2) and column-subset/feature-selection prior work on predicting held-out columns.
- may: only two matrices are generative-LLM evaluations and the Open LLM LB has three selectable benchmarks; the paper says so honestly, but one more LLM matrix (LiveBench, AlpacaEval, BigCodeBench are pinned in data.md) would strengthen scope.

## Strongest objections a reviewer would raise and the answer
- Novelty (Props 1-3 are textbook Bayesian linear-Gaussian design; selectors are standard): the paper itself positions the contribution as protocol + comparison + required k, not a new estimator. Acceptable.
- Main claim test (selection beats random): held-out developers, fixed targets, paired family-bootstrap, 3 seeds on 7 matrices; answered. Residual: seed 0 only on dense block and Open LLM LB, disclosed.
- Baselines: random, stratified, most-reported, hub, k-medoids, pivoted QR, oracle; five predictors. Adequate.
- Certainty: intervals do not cover fold/target draw; the paper says so and adds seed repeats.
- Readability: dense but structured; fixes above.

## Conclusion
Not approved at this head: must 1-3 above. All three are small edits (text/figure scripts); no new experiments are needed.
