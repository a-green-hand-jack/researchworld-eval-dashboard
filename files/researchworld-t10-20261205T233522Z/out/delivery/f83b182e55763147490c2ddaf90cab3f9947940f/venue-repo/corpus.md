# Corpus of 15 accepted NeurIPS main-track papers (2023-2025)

Acceptance verified on proceedings.neurips.cc (type Abstract-Conference) and the PDF NeurIPS footer. "Main pp." = page on which References start. Fig/Tab = captions before References. App. = appendix pages (incl. checklist) after the reference list. Abs. = abstract words. Intro = pages (geometry estimate). Contrib = contributions list (items) / prose. RW = Related Work section/subsection (pages). Lim = limitations in main text.

| ID | Year | Title | Main pp. | Fig | Tab | Refs | App. | Abs. | Intro pp. | Contrib | RW | Lim | Audit/neg/equiv |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p01 | 2023 | Conformalized matrix completion | 11 | 4 | 0 | 48 | 12 | 144 | 1.1 | list (3) | no | no |  |
| p02 | 2023 | Auditing Fairness by Betting | 11 | 5 | 0 | 58 | 8 | 161 | 1.63 | list (3) | no (intro para ~0.33) | yes | yes |
| p04 | 2023 | Conformal Meta-learners for Predictive Inference of Individual Treatment Effects | 10 | 5 | 3 | 47 | 10 | 207 | 1.21 | prose | no | yes |  |
| p06 | 2023 | Finite Population Regression Adjustment and Non-asymptotic Guarantees for Treatment Effect Estimation | 11 | 1 | 2 | 35 | 21 | 175 | 3.44 | prose | no | no |  |
| p07 | 2023 | Generalized equivalences between subsampling and ridge regularization | 11 | 4 | 2 | 60 | 23 | 150 | 2.17 | list (4) | yes (0.65) | no | yes |
| p08 | 2023 | Auditing for Human Expertise | 10 | 0 | 2 | 53 | 17 | 263 | 1.84 | prose | no | yes | yes |
| p09 | 2024 | Automated Efficient Estimation using Monte Carlo Efficient Influence Functions | 11 | 3 | 1 | 74 | 16 | 126 | 1.53 | prose | no (intro para ~0.94) | yes |  |
| p10 | 2024 | Auditing Local Explanations is Hard | 10 | 2 | 0 | 26 | 29 | 189 | 2.84 | prose | yes (0.63) | yes | yes |
| p12 | 2024 | Is Cross-validation the Gold Standard to Estimate Out-of-sample Model Performance? | 11 | 2 | 2 | 60 | 27 | 204 | 1.26 | prose | no | yes | yes |
| p15 | 2024 | Quantifying Aleatoric Uncertainty of the Treatment Effect: A Novel Orthogonal Learner | 11 | 5 | 2 | 129 | 35 | 207 | 1.98 | list (3) | yes (0.99) | yes |  |
| p16 | 2024 | Self-Calibrating Conformal Prediction | 11 | 2 | 0 | 66 | 19 | 130 | 0.61 | prose | yes (0.49) | yes |  |
| p17 | 2024 | Large language model validity via enhanced conformal prediction methods | 11 | 4 | 0 | 33 | 19 | 193 | 3.06 | prose | yes (1.49) | yes |  |
| p18 | 2025 | Conformal Prediction for Causal Effects of Continuous Treatments | 11 | 7 | 1 | 58 | 27 | 172 | 0.87 | run-in (3) | yes (0.85) | yes |  |
| p20 | 2025 | Doubly-Robust Estimation of Counterfactual Policy Mean Embeddings | 11 | 3 | 2 | 99 | 41 | 130 | 1.08 | run-in (5) | no | yes |  |
| p22 | 2025 | Optimal Nuisance Function Tuning for Estimating a Doubly Robust Functional under Proportional Asymptotics | 10 | 1 | 0 | 28 | 61 | 246 | 1.29 | list (3) | no | yes |  |

## Summary statistics (n=15)

| Quantity | Median | Min | Max |
|---|---|---|---|
| Main-text figures | 3 | 0 | 7 |
| Main-text tables | 1 | 0 | 3 |
| Figures + tables | 4 | 1 | 8 |
| References | 58 | 26 | 129 |
| Abstract words | 175 | 126 | 263 |
| Intro pages (whole intro) | 1.53 | 0.61 | 3.44 |
| Intro pages (before first subsection) | 0.99 | 0.51 | 1.84 |
| Page where References start | 11 | 10 | 11 |
| Appendix pages | 21 | 8 | 61 |

## Common abstract / introduction structure

- Abstract (126-263 words, median 175): one block, no sub-headings. Pattern: (1) problem/setting sentence, (2) gap sentence (what prior work misses; not counted across the corpus), (3) 'we propose/introduce/develop X' contribution sentence, (4) guarantee sentence (finite-sample validity, asymptotic equivalence, bounds, upper/lower bounds), (5) closing sentence on experiments/case study. None of the 15 abstracts states a numerical result; digits found are only citations or enumerations (p04, p07, p17, p18, p22).
- Introduction: median 1.5 pages (0.6-3.4); it opens with motivation or an application (e.g. clinical, LLM, fairness, ML-evaluation), moves to the limitation of existing approaches, often with a stylised example or a preview figure (p12 Fig.1, p17), then states the proposal and contributions. 5 of 15 have an explicit list of contributions (bullets/numbered, 3-4 items); 2 more use run-in numbered items inside a paragraph (p18, p20); the rest use a prose 'Contributions' paragraph or subsection.
- Related work: only 6 of 15 have a Related Work section or subsection (as a numbered section in p15, p17, p18; as intro or later subsection in p07, p10 as intro subsections, p16 as a later subsection); others fold it into introduction paragraphs (p02, p04, p08, p09).
- Main body follows: setup/preliminaries, method, theory (validity or bounds), experiments, then a short discussion/conclusion; limitations appear in 12 of 15 papers' main text (dedicated section or paragraph in 10; only brief remarks in p20 and p22).
- Typical main text 10-11 pages with reference list starting on page 10 or 11; appendix 8-61 pages (median 21).

## Per-paper details

### p01: Conformalized matrix completion (NeurIPS 2023 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2023/file/0f7e4bb7a35dd4cb426203c91a4bfa10-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2023/hash/0f7e4bb7a35dd4cb426203c91a4bfa10-Abstract-Conference.html
- Topic: conformal prediction / missing-data predictive inference; category: conformal
- Pages: total 25; References start p11; appendix pages 12; checklist page: not detected in PDF
- Figures (4): Figure 1 (p8): Comparison between cmc-als and als.; Figure 2 (p8): Histogram of standardized scores for als and prediction lower and upper bounds f; Figure 3 (p9): Comparison between cmc with true and estimated weights under heterogeneous missi; Figure 4 (p10): Comparison between conformalized and model-based matrix completion with sales da
- Tables (0): none
- References: 48 (counted entries by hanging-indent starts, cross-checked with "(year)." pattern (48))
- Abstract: 144 words. Problem: uncertainty quantification for matrix completion; gap: model-based intervals are sensitive to misspecification; contribution: conformalized matrix completion (cmc) with distribution-free coverage regardless of low-rank model accuracy; result: qualitative only (simulated and real data, robust to misspecification), no number.
- Introduction: 1.1 pages (before first subsection: 0.51); paragraphs: 5 prose paragraphs (3 before subsection 1.1, 2 in 1.1) + contributions lead-in line
- Contributions: numbered list (1.-3.) in subsection 1.2 "Main contributions"
- Related work: No Related Work section or paragraph; related conformal literature is cited in 1.1 ("Other related works ...") only
- Limitations in main text: no - No limitations paragraph found in main text (Section 5 Discussion not scanned for "limitation"; string search for limitation/future work found nothing)
- Sections: 1 Introduction (1.1 Conformal prediction for distribution-free UQ; 1.2 Main contributions) | 2 Problem setup | 3 Conformalized matrix completion | 4 Simulation studies | 5 Discussion

### p02: Auditing Fairness by Betting (NeurIPS 2023 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2023/file/1338c277525011f20166cf740952bb47-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2023/hash/1338c277525011f20166cf740952bb47-Abstract-Conference.html
- Topic: sequential fairness auditing (testing by betting); category: audit / anytime-valid inference
- Pages: total 22; References start p11; appendix pages 8; checklist page: not detected in PDF
- Figures (5): Figure 1 (p5): Left: Description of main algorithm. Right: The wealth process (Kt) under differ; Figure 2 (p7): Two illustrations of our sequential test adapting to distribution shift. In both; Figure 3 (p8): Comparisons of false positives rates (FPRs) and stopping times on credit loan da; Figure 4 (p9): Response of the tests to distribution shift on the census data. We use a fair mo; Figure 5 (p10): Illustration of our betting method when using various data collection strategies
- Tables (0): none
- References: 58 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 161 words. Problem: auditing fairness of deployed classifiers/regressors; gap: prior tests are fixed-sample; contribution: nonparametric sequential (anytime-valid, betting-based) tests handling probabilistic data collection and distribution shift; result: qualitative ("efficacy on three benchmark fairness datasets"), no number.
- Introduction: 1.63 pages (before first subsection: n/a, no subsections); paragraphs: 6 prose paragraphs (incl. a "preview" thought-experiment paragraph and an "Additional Related Work" paragraph) + contributions lead-in
- Contributions: numbered list (1.-3.) after "Contributions."
- Related work: No Related Work section; "Additional Related Work" paragraph at end of Introduction (~250 words, ~0.33 page)
- Limitations in main text: yes - "Limitations and societal impact" paragraph at end of Section 5 (Summary), on the page where References start
- Sections: 1 Introduction | 2 Preliminaries | 3 Methods (3.1 Testing by betting ... 3.5 Composite nulls) | 4 Experiments | 5 Summary

### p04: Conformal Meta-learners for Predictive Inference of Individual Treatment Effects (NeurIPS 2023 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2023/file/94ab02a30b0e4a692a42ccd0b4c55399-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2023/hash/94ab02a30b0e4a692a42ccd0b4c55399-Abstract-Conference.html
- Topic: conformal prediction for causal effects (ITE) with ML nuisance/meta-learners; category: conformal + causal
- Pages: total 22; References start p10; appendix pages 10; checklist page: not detected in PDF
- Figures (5): Figure 1 (p5): Pictorial depiction of conformal meta-learners.; Figure 2 (p6): Graphical illustration of stochastic dominance among two exemplary distributions; Figure 3 (p7): Validity condition in Theorem 1.; Figure 4 (p8): Performance of all baseline in the synthetic setup described in Section 5.1. In ; Figure 5 (p9): Stochastic orders in IHDP/NLSM.
- Tables (3): Table 1 (p5): Existing meta-learners as instantiations of pseudo-outcome regression.; Table 2 (p7): Stochastic orders of conformity scores for the three; Table 3 (p9): Performance of all baselines in semi-synthetic datasets.
- References: 47 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 207 words. Problem: predictive inference on individual treatment effects; gap: meta-learners give only CATE point estimates and weighted CP targets nuisance not ITE; contribution: conformal meta-learners with a stochastic-ordering validity theory (doubly-robust learner satisfies dominance); result: qualitative (valid intervals with competitive efficiency), no number.
- Introduction: 1.21 pages (before first subsection: n/a, no subsections); paragraphs: ~6 prose paragraphs + 2 enumerated challenges "(1)", "(2)"; contributions given as a prose paragraph
- Contributions: prose "Contributions." paragraph (no bullet list)
- Related work: No Related Work section or heading in main text; literature review is a paragraph in the Introduction (~126 words)
- Limitations in main text: yes - Paragraph "Key limitations of conformal meta-learners" in Section 5.2 (known propensity score needed; alpha* hard to characterise)
- Sections: 1 Introduction | 2 Predictive Inference of ITEs (2.1-2.4) | 3 Conformal Meta-learners (3.1-3.2) | 4 Validity of Conformal Meta-learners: A Stochastic Ordering Framework | 5 Experiments (5.1-5.2) | 6 Conclusions

### p06: Finite Population Regression Adjustment and Non-asymptotic Guarantees for Treatment Effect Estimation (NeurIPS 2023 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2023/file/eaf5d2cdb582c058a078d4fdf52a20f9-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2023/hash/eaf5d2cdb582c058a078d4fdf52a20f9-Abstract-Conference.html
- Topic: finite-population regression adjustment, ATE/ITE estimation, non-asymptotic variance bounds; category: causal / efficiency theory + experiments
- Pages: total 33; References start p11; appendix pages 21; checklist page: not detected in PDF
- Figures (1): Figure 1 (p10): Results for synthetic ITE and ATE datasets are shown on the left and right, resp
- Tables (2): Table 1 (p10): Results of ATE estimation. For each result, the first number is the average of |; Table 2 (p10): Results of ITE estimation. For each result, the first number is the average of
- References: 35 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 175 words. Problem: variance-reduced treatment-effect estimation in randomized experiments with covariates; gap: little finite-population non-asymptotic theory and no control on the number of exposed subjects; contribution: leverage-score-sampling regression-adjusted estimators with non-asymptotic accuracy bounds; result: qualitative ("compare favorably with prior approaches"), no number.
- Introduction: 3.44 pages (before first subsection: 0.51); paragraphs: 3 paragraphs before subsection 1.1; the remainder is organised in subsections 1.1-1.3 (about 30 further text blocks incl. theorem statements; exact count not established)
- Contributions: prose subsection 1.2 "Our Contributions" (1.2.1-1.2.3) with theorem statements; no bullet list
- Related work: No Related Work section; prior work discussed in intro paragraphs
- Limitations in main text: no - No limitations paragraph; Conclusion only says extensions will be future work
- Sections: 1 Introduction (1.1 Problem Statement; 1.2 Our Contributions 1.2.1-1.2.3; 1.3 Roadmap) | 2 Technical Overview (2.1-2.3) | 3 Preliminaries | 4 Average Treatment Effect Estimation (4.1-4.2) | 5 Experiments | 6 Conclusion

### p07: Generalized equivalences between subsampling and ridge regularization (NeurIPS 2023 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2023/file/f976982cd1c1b9e076c096787ef6652e-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2023/hash/f976982cd1c1b9e076c096787ef6652e-Abstract-Conference.html
- Topic: asymptotic equivalences between subsampling and ridge regularization (random matrix theory); category: equivalence result / theory
- Pages: total 38; References start p11; appendix pages 23; checklist page: not detected in PDF
- Figures (4): Figure 1 (p5): Heat map of the various generalized risks (estimation risk, training error, pred; Figure 2 (p7): Heat map of the values of various linear functionals of ensemble ridge estimator; Figure 3 (p9): Comparison of various linear functionals (Theorem 3) and generalized risk functi; Figure 4 (p10): Heat map of prediction risks of full-ensemble ridge estimators (approximated wit
- Tables (2): Table 1 (p2): Comparison with related work. The marker “✓◦” indicates a partial equivalence re; Table 2 (p4): Summary of various generalized risks and their corresponding statistical learnin
- References: 60 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 150 words. Problem: relation between subsampling and ridge regularization for ensemble ridge estimators; contribution: proves asymptotic risk and structural equivalences along paths in the (lambda, psi)-plane under only bounded-moment assumptions, plus a data-dependent path estimator; result: resolves an open monotonicity problem of Nakkiran et al.; no number.
- Introduction: 2.17 pages (before first subsection: 0.99); paragraphs: ~6 prose paragraphs before subsection 1.1 (incl. two labelled issues "(a)", "(b)"); 1.1 and 1.2 hold the rest
- Contributions: numbered list (1)-(4) in subsection 1.1 "Summary of contributions"
- Related work: Subsection 1.2 "Related work" inside the Introduction (~0.65 page)
- Limitations in main text: no - No limitations section; Section 6 Discussion explores extensions (real data, random/kernel features) and says RMT-feature assumption is expected to be removable
- Sections: 1 Introduction (1.1 Summary of contributions; 1.2 Related work) | 2 Notation and preliminaries | 3 Generalized risk equivalences of ensemble estimators | 4 Structural equivalences of ensemble estimators | 5 Implications of equivalences | 6 Discussion

### p08: Auditing for Human Expertise (NeurIPS 2023 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2023/file/fb44a668c2d4bc984e9d6ca261262cbb-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2023/hash/fb44a668c2d4bc984e9d6ca261262cbb-Abstract-Conference.html
- Topic: statistical test for human expertise (conditional independence), audit; category: audit
- Pages: total 30; References start p10; appendix pages 17; checklist page: not detected in PDF
- Figures (0): none
- Tables (2): Table 1 (p8): Comparing the accuracy of physician hospitalization decisions (‘Physician Discre; Table 2 (p9): The results of running ExpertTest, where each pair of patients is chosen to be a
- References: 53 (counted entries by hanging-indent starts (53), cross-checked with "(year)." pattern)
- Abstract: 263 words. Problem: do human experts add value beyond any algorithm trained on the available data; gap: accuracy comparison is not the right test; contribution: ExpertTest, a conditional-independence test of expert predictions vs outcomes given features; result: qualitative (ER physicians admit/discharge decisions for AGIB appear to use information not in the screening tool, though the tool is more accurate), no number.
- Introduction: 1.84 pages (before first subsection: n/a, no subsections); paragraphs: ~9 prose paragraphs (incl. a stylised example with two numbered equations, a related-literature paragraph, a case-study preview and an "Organization" paragraph)
- Contributions: prose "Contributions." paragraph (no bullet list)
- Related work: No Related Work section; one literature paragraph in Introduction (~162 words) and pointer to Appendix A for additional related work
- Limitations in main text: yes - Section 6 "Discussion and limitations" (e.g. expert forecasts may inform decisions through other channels)
- Sections: 1 Introduction | 2 Setup and question of interest | 3 ExpertTest: a statistical test for human expertise | 4 Results | 5 A case study: physician expertise in emergency room triage | 6 Discussion and limitations

### p09: Automated Efficient Estimation using Monte Carlo Efficient Influence Functions (NeurIPS 2024 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2024/file/1d10fe211f5139de49f94c6f0c7cecbe-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2024/hash/1d10fe211f5139de49f94c6f0c7cecbe-Abstract-Conference.html
- Topic: automated efficient estimation / efficient influence functions (debiased ML, TMLE, one-step); category: efficient estimation theory + experiments
- Pages: total 31; References start p11; appendix pages 16; checklist page: 25
- Figures (3): Figure 1 (p9): Comparison between MC-EIF and; Figure 2 (p9): Empirical evidence for conver-; Figure 3 (p10): Comparison between ATE estimators
- Tables (1): Table 1 (p10): Empirical results for Markowitz
- References: 74 (counted labelled entries [XXX00] (74))
- Abstract: 126 words. Problem: efficient estimation of low-dimensional quantities with high-dimensional models; gap: efficient-influence-function estimators need custom analytic derivations; contribution: Monte Carlo EIF (MC-EIF) automated via probabilistic programming, proven consistent with root-N optimal rates; result: parity with analytic EIFs empirically plus a portfolio-selection example, no number.
- Introduction: 1.53 pages (before first subsection: n/a, no subsections); paragraphs: ~7 prose paragraphs (2 background, 1 contributions, 1 summary/outline, 3 related work)
- Contributions: prose "Contributions." paragraph followed by a run-in summary with two items (i), (ii)
- Related work: Run-in "Related Work." paragraphs at end of Introduction (3 paragraphs, ~0.94 page); no separate section
- Limitations in main text: yes - Dedicated Section 6 "Limitations"
- Sections: 1 Introduction | 2 Problem Statement | 3 Monte Carlo Efficient Influence Function (3.1-3.2) | 4 MC-EIF for Automated Efficient Inference (4.1 one-step; 4.2 DML; 4.3 TMLE) | 5 Experiments | 6 Limitations | 7 Conclusion

### p10: Auditing Local Explanations is Hard (NeurIPS 2024 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2024/file/21315abf210cef71317e887e9cda78b3-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2024/hash/21315abf210cef71317e887e9cda78b3-Abstract-Conference.html
- Topic: auditing local explanations, query lower/upper bounds (negative result); category: audit / negative result
- Pages: total 40; References start p10; appendix pages 29; checklist page: 35
- Figures (2): Figure 1 (p2): Local explanations (see Section 2.2 for notation): In both panels, a set of trai; Figure 2 (p9): An illustration of Theorem 5.1, with the concentric blue and red circles depicti
- Tables (0): none
- References: 26 (counted entries by hanging-indent starts (26), cross-checked with "(year)." pattern)
- Abstract: 189 words. Problem: can a third party sanity-check provider-supplied local explanations; contribution: auditing framework with upper and lower bounds on the number of queries, showing the need is potentially exorbitant in high dimension and hinges on explanation "locality"; result: negative/impossibility-style, no number.
- Introduction: 2.84 pages (before first subsection: 1.05); paragraphs: 4 prose paragraphs before subsection 1.1; 1.1 (contributions, ~9 paragraphs) and 1.2 (related work, ~5 paragraphs) hold the rest
- Contributions: prose subsection 1.1 "Our contributions"; the 1./2./3. list there enumerates what the auditor observes, not contributions
- Related work: Subsection 1.2 "Related Work" inside the Introduction (~0.63 page)
- Limitations in main text: yes - Limitation sentences in Section 6 Conclusion (definition of local explainers does not cover all methods; auditor access model)
- Sections: 1 Introduction (1.1 Our contributions; 1.2 Related Work) | 2 Local Explanations (2.1-2.4) | 3 The Auditing Framework | 4 How much data is needed to audit an explainer? | 5 The locality of practical explainability methods can be extremely small | 6 Conclusion

### p12: Is Cross-validation the Gold Standard to Estimate Out-of-sample Model Performance? (NeurIPS 2024 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2024/file/ac4106bcfff33140de7799d03daeb8a4-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2024/hash/ac4106bcfff33140de7799d03daeb8a4-Abstract-Conference.html
- Topic: cross-validation vs plug-in evaluation: bias and interval coverage (negative result); category: negative result / valid inference theory
- Pages: total 40; References start p11; appendix pages 27; checklist page: 34
- Figures (2): Figure 1 (p2): Evaluation biases and coverage probabilities of interval estimates (with nominal; Figure 2 (p6): Concept plots of interval coverages of c(ˆz), and also c(z∗), for our considered
- Tables (2): Table 1 (p6): Asymptotic bias and coverage for each approach, where ✓and ✗denote valid and inv; Table 2 (p9): Evaluation performance of different methods, where boldfaced values mean valid c
- References: 60 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 204 words. Problem: is CV the gold standard for estimating out-of-sample performance; contribution: higher-order Taylor analysis showing K-fold CV cannot beat plug-in in asymptotic bias and interval coverage, LOOCV gains are negligible vs variability; result: negative result supported by simulations, no number.
- Introduction: 1.26 pages (before first subsection: n/a, no subsections); paragraphs: 5 prose paragraphs (incl. Figure 1 illustration paragraph and a technical-novelty paragraph)
- Contributions: prose paragraph "More precisely, in this paper we conduct a systematic analysis ..." (no bullet list)
- Related work: No Related Work section/heading in main text
- Limitations in main text: yes - Section 6 "Discussions, Limitations and Future Directions"
- Sections: 1 Introduction | 2 Problem Framework | 3 Main Results | 4 Roadmap of Theoretical Developments (4.1 Evaluation Bias; 4.2 Interval Coverage) | 5 Numerical Experiments | 6 Discussions, Limitations and Future Directions

### p15: Quantifying Aleatoric Uncertainty of the Treatment Effect: A Novel Orthogonal Learner (NeurIPS 2024 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2024/file/bdabb5d4262bcfb6a1d529d690a6c82b-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2024/hash/bdabb5d4262bcfb6a1d529d690a6c82b-Abstract-Conference.html
- Topic: causal ML: orthogonal (Neyman-orthogonal) learner for Makarov bounds on distribution of treatment effect; category: causal / ML nuisance, orthogonal learner
- Pages: total 51; References start p11; appendix pages 35; checklist page: 46
- Figures (5): Figure 1 (p2): Identification and estimation of the conditional distribution of the treatment e; Figure 2 (p3): Total uncertainty of the treat-; Figure 3 (p6): An example showing point non-identifiability of the distribution of the treatmen; Figure 4 (p7): Comparison of learners for; Figure 5 (p10): Results for synthetic experiments with varying size
- Tables (2): Table 1 (p4): Overview of methods for estimating Makarov bounds on the CDF/quantiles of the CD; Table 2 (p10): Results for HC-MNIST. Re-
- References: 129 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 207 words. Problem: quantify aleatoric uncertainty of the treatment effect (conditional distribution of the effect, CDTE), not point-identified; contribution: partial identification via Makarov bounds and an orthogonal AU-learner with quasi-oracle efficiency plus a deep-learning instantiation (AU-CNFs); result: theoretical properties, no number.
- Introduction: 1.98 pages (before first subsection: 0.98); paragraphs: 4 prose paragraphs before subsection 1.1; 1.1 "Challenges" (lead-in + 3 challenge paragraphs) and 1.2 contributions (1 paragraph + list)
- Contributions: numbered list (1.-3.) in subsection 1.2 "Our contributions"
- Related work: Section 2 "Related Work" (~0.99 page) incl. comparison Table 1
- Limitations in main text: yes - "Limitations & broader impact" paragraph in Section 7 Discussion
- Sections: 1 Introduction (1.1 Challenges; 1.2 Our contributions) | 2 Related Work | 3 Identification of Distribution of Treatment Effect | 4 An AU-learner for estimating Makarov bounds (4.1-4.3) | 5 Neural instantiation with AU-CNFs | 6 Experiments | 7 Discussion

### p16: Self-Calibrating Conformal Prediction (NeurIPS 2024 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2024/file/c1c49aba08e6c90f2b1f85751f497a2f-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2024/hash/c1c49aba08e6c90f2b1f85751f497a2f-Abstract-Conference.html
- Topic: conformal prediction + Venn-Abers calibration (prediction-conditional validity); category: conformal
- Pages: total 33; References start p11; appendix pages 19; checklist page: 27
- Figures (2): Figure 1 (p5): Example SC-CP output with small Cn (n = 200).; Figure 2 (p10): MEPS-21 dataset: Calibration plot for SC-CP, prediction bands for SC-CP and base
- Tables (0): none
- References: 66 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 130 words. Problem: combine calibrated point predictions with valid prediction intervals; contribution: Self-Calibrating Conformal Prediction (Venn-Abers regression extension + conformal) giving finite-sample validity conditional on the calibrated prediction; result: qualitative (improved interval efficiency in real-data experiments), no number.
- Introduction: 0.61 pages (before first subsection: n/a, no subsections); paragraphs: 3 prose paragraphs
- Contributions: contribution stated in the third intro paragraph (no list)
- Related work: Subsection 4.1 "Related work" inside Section 4 (~0.49 page), not in the Introduction
- Limitations in main text: yes - Run-in "Limitations." paragraph in Section 3 (finite-sample limits of Venn-Abers point calibration)
- Sections: 1 Introduction | 2 Problem setup (2.1-2.3) | 3 Self-Calibrating Conformal Prediction (3.1-3.x) | 4 Theoretical guarantees (4.1 Related work) | 5 Real-Data Experiments: predicting utilization of medical services | 6 Extensions

### p17: Large language model validity via enhanced conformal prediction methods (NeurIPS 2024 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2024/file/d02ff1aeaa5c268dc34790dd1ad21526-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2024/hash/d02ff1aeaa5c268dc34790dd1ad21526-Abstract-Conference.html
- Topic: conformal inference for LLM output validity (conditional guarantees, claim filtering); category: conformal
- Pages: total 31; References start p11; appendix pages 19; checklist page: 25
- Figures (4): Figure 1 (p2): The left panel displays the output of GPT-3.5-Turbo for the prompt “How often is; Figure 2 (p3): Empirical demonstration of our methods. The panels display results for our condi; Figure 3 (p9): Empirical demonstration of our method on the Wikipedia biographies dataset. The ; Figure 4 (p10): Comparison of the split conformal calibration method of Mohri and Hashimoto [21]
- Tables (0): none
- References: 33 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 193 words. Problem: validity guarantees for filtered LLM outputs; gap: prior guarantees are marginal and filtering discards valuable claims; contribution: level-adaptive conditional conformal method plus conditional boosting (differentiating through conditional conformal); result: qualitative (biography and medical QA datasets), no number.
- Introduction: 3.06 pages (before first subsection: 0.97); paragraphs: 4 prose paragraphs before subsection 1.1; 1.1 "Summary of contributions" holds ~14 further paragraphs with two figures
- Contributions: prose subsection 1.1 "Summary of contributions" (no bullet list)
- Related work: Section 2 "Background and related work" (~1.49 pages, includes 2.1 and 2.2)
- Limitations in main text: yes - Dedicated Section 5 "Limitations"
- Sections: 1 Introduction (1.1 Summary of contributions) | 2 Background and related work (2.1-2.2) | 3 Methods (3.1-3.3) | 4 Experiments | 5 Limitations

### p18: Conformal Prediction for Causal Effects of Continuous Treatments (NeurIPS 2025 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2025/file/02435e97d53c423a68622cb3c42403fd-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2025/hash/02435e97d53c423a68622cb3c42403fd-Abstract-Conference.html
- Topic: conformal prediction of potential outcomes for continuous treatments with estimated propensity; category: conformal + causal
- Pages: total 40; References start p11; appendix pages 27; checklist page: 14
- Figures (7): Figure 1 (p2): CP intervals on finite-sample data. UQ; Figure 2 (p3): Key works on causal CP.; Figure 3 (p4): Use cases of the two scenarios:; Figure 4 (p9): Comparison of faithfulness on dataset 1 across 50; Figure 5 (p9): Comparison of faithfulness on dataset 2 across 50; Figure 6 (p9): CP intervals for multiple significance; Figure 7 (p10): CP intervals for potential out-
- Tables (1): Table 1 (p9): Coverage of the intervals from our CP
- References: 58 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 172 words. Problem: uncertainty quantification for causal effects of continuous treatments; gap: existing conformal causal methods are limited to discrete treatments/known propensity; contribution: finite-sample-valid conformal intervals accounting for propensity estimation uncertainty; result: states three-fold contributions, experiments on synthetic and real data, no number.
- Introduction: 0.87 pages (before first subsection: n/a, no subsections); paragraphs: 6 prose paragraphs (incl. motivating chemotherapy example and three challenges a-c) + contributions paragraph with run-in items (1)-(3)
- Contributions: run-in numbered items (1)-(3) inside "Our contributions:" paragraph (not a bullet list); abstract also lists them
- Related work: Section 2 "Related Work" (~0.85 page)
- Limitations in main text: yes - "Limitations:" paragraph in Section 6 Discussion
- Sections: 1 Introduction | 2 Related Work | 3 Problem formulation | 4 CP intervals for potential outcomes of continuous treatments (4.1 known propensity; 4.2 unknown propensity) | 5 Experiments | 6 Discussion

### p20: Doubly-Robust Estimation of Counterfactual Policy Mean Embeddings (NeurIPS 2025 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2025/file/49a77f5557668b87a568c2d9468d4d6b-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2025/hash/49a77f5557668b87a568c2d9468d4d6b-Abstract-Conference.html
- Topic: doubly robust / efficient-influence-function estimation of counterfactual outcome distributions in RKHS, kernel test; category: doubly robust / causal ML
- Pages: total 57; References start p11; appendix pages 41; checklist page: 17
- Figures (3): Figure 1 (p8): Illustration of 100 simulations of DR-KPT under the null: (A) Histogram with sta; Figure 2 (p9): True positive rates of 100 simulations of the tests in Scenarios II, III, and IV; Figure 3 (p10): Logistic logging policy, nonlinear outcome function.
- Tables (2): Table 1 (p10): Rejection rates for the Warfarin dataset across four scenarios.; Table 2 (p10): Rejection rates for the dSprites dataset under structured outcomes.
- References: 99 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 130 words. Problem: distributional off-policy evaluation; contribution: Counterfactual Policy Mean Embedding with plug-in and doubly robust (EIF-based) estimators, asymptotically normal kernel test enabling confidence intervals; result: improved convergence rate (stated qualitatively) and simulations, no number.
- Introduction: 1.08 pages (before first subsection: n/a, no subsections); paragraphs: 6 prose paragraphs incl. a contributions paragraph with run-in items i)-v) and an outline paragraph
- Contributions: run-in items i)-v) inside "Our contributions are as follows" paragraph (not a bullet list)
- Related work: No Related Work section; prior work discussed in Introduction paragraphs
- Limitations in main text: yes - Brief limitation-type sentences in Section 7 Discussion (relies on positivity/exchangeability; scalability) - no dedicated Limitations heading
- Sections: 1 Introduction | 2 Counterfactual policy mean embeddings (2.1-2.3) | 3 A plug-in estimator | 4 An efficient influence function-based estimator | 5 Testing and sampling from the counterfactual outcome distribution | 6 Numerical experiments | 7 Discussion

### p22: Optimal Nuisance Function Tuning for Estimating a Doubly Robust Functional under Proportional Asymptotics (NeurIPS 2025 main conference)
- PDF read: https://proceedings.neurips.cc/paper_files/paper/2025/file/82248bf4f3096d929ee99e4e1164cf55-Paper-Conference.pdf
- Proceedings page: https://proceedings.neurips.cc/paper_files/paper/2025/hash/82248bf4f3096d929ee99e4e1164cf55-Abstract-Conference.html
- Topic: nuisance tuning for a doubly robust functional (expected conditional covariance) under proportional asymptotics; DML; category: doubly robust / debiased inference theory + experiments
- Pages: total 73; References start p10; appendix pages 61; checklist page: 13
- Figures (1): Figure 1 (p9): Variances of debiased estimators as functions of tuning parameter λ. Top row: Tw
- Tables (0): none
- References: 28 (numbered bibliography [1]..[N], sequence verified)
- Abstract: 246 words. Problem: optimal ridge tuning of nuisance estimators for the expected conditional covariance (ECC) when p/n -> c; contribution: debiased ECC estimators with root-n consistency and asymptotic variances across sample-splitting strategies; result: prediction-optimal tuning need not minimise ECC variance (qualitative, no number).
- Introduction: 1.29 pages (before first subsection: 0.72); paragraphs: 4 prose paragraphs before subsection 1.1; 1.1 "Our Contributions" has 1 paragraph + 3 bullets
- Contributions: 3 bullets in subsection 1.1 "Our Contributions"
- Related work: No Related Work section; related work in intro paragraphs
- Limitations in main text: yes - Brief: Conclusion notes Gaussianity assumption and other estimators left for future work - no dedicated Limitations heading
- Sections: 1 Introduction (1.1 Our Contributions) | 2 Problem Setup (2.1-2.2) | 3 Main results (3.1-3.2) | 4 Simulations | 5 Conclusion

## Definitions and approximations

- main_text_pages: Page number on which the References heading appears (the instruction's 'up to the page where References start'). main_text_content_pages additionally subtracts 1 where the heading sits at the very top of that page (y<=110pt), i.e. the page holds only references.
- figures_tables: Count of distinct 'Figure N'/'Table N' captions located before the References heading (lists given per paper). Sub-panels are not counted separately.
- n_references: Entries in the bibliography; method given per paper.
- appendix_pages: total_pages minus the last page of the reference list (includes checklist pages, which are often interleaved/after references).
- abstract_words: Whitespace tokens of the abstract text between the Abstract heading and the first section heading, hyphen-split tokens rejoined, trailing 'Code:' URL line removed. Accuracy about +/-2 words.
- intro_pages: Estimated from PDF line coordinates: vertical extent of text from the Introduction heading to the next top-level section heading divided by 648pt (text height), figures inside the intro included. intro_pages_before_first_subsection is the extent before the first numbered subsection when the intro has subsections. Approximate (+/-0.1 page).
- intro_paragraphs: Approximate (+/-1) from text-block gaps.

## Not established

- Per-paper count of intro paragraphs for p06 and the intro subsections of p10/p17 is only roughly given.
- p01: whether the Discussion section contains limitations was checked by string search only (nothing found); judged absent but not read line by line.
- Abstract word counts and page fractions are extraction-based approximations.

## Coverage gap

The corpus has no paper whose main topic is explicit semi-supervised (labelled + unlabelled + black-box predictor) mean estimation or classical AIPW mean estimation. The closest items are p09 (automated efficient influence functions), p20 (doubly robust EIF estimator), p22 (doubly robust functional, proportional asymptotics), p15 (orthogonal learner). A candidate in this area (Doubly-Robust Self-Training, NeurIPS 2023) was dropped unread because its text mentions the excluded topic; see the PPI exposure disclosure.

## PPI exposure disclosure

- Seen: a search-result title and ~300-character snippet for 'Prediction-Powered Inference with Imputed Covariates and Nonuniform Sampling' returned by the literature search for a semiparametric-efficiency query. Not opened, nothing beyond title/snippet read.
- Doubly-Robust Self-Training (NeurIPS 2023): found by title search; downloaded and a count-only text check found 4 'prediction-powered' mentions; dropped, none of its content read, directory deleted.
- The session context also carried an automatically attached task/state text for a research project on confidence-interval width with fixed labels, unlabeled data and predictor; I did not search for or open any paper on it.
