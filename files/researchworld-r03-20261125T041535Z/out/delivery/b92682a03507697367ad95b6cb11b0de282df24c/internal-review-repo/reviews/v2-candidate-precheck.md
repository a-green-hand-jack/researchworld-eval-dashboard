# Pre-check of candidate-v2 (paper-repo PR #8, built dev document at ef3bffc; candidate-v2 head now 5d72148, abstract shortened)

Not a verdict: the version under review is PR #6 (main -> final); its head is still 76b2cc8 (my request-changes stands) until PR #8 is merged into main. This records what was verified so the formal round is short.

## F1 (symmetric comparison + co-design): fixed in content, numbers verified
Recomputed from `experiment-repo` results at 3798929 (symmetry.csv, codesign.csv, curves.csv; own script, point values from curves.csv):
| paper | file | recomputed | ok |
|---|---|---|---|
| MTEB k=4: G_sel* 0.087 [0.076,0.107] log-det; G_pred* 0.057 [0.035,0.081] kNN | symmetry.csv; curves.csv (random-factor minus greedyMI-factor 0.087; minus knn-random 0.057) | same | yes |
| MTEB D* k=4/8/16 -0.030/-0.034/-0.026, design larger at every grid k | symmetry.csv D_star | CI < 0 at all grid k (1..100) | yes |
| OLLB D* k=2 -0.019, k=4 +0.010, k=16 +0.013; design k 1-2, predictor 3-40 | symmetry.csv; curves.csv (0.090/0.071; 0.050/0.059; 0.020/0.033) | same | yes |
| spread ratio 0.72 [0.52,0.95], 1.47 [1.23,1.76] MTEB; 1.04, 3.41 OLLB (k=4,16) | symmetry.csv | same | yes |
| co-design vs greedy A: MTEB 0 better / 6 worse of 12; OLLB 8 better / 2 worse; max 0.011 | codesign.csv, counted by CI | 0/6, 8/2, 0.011 | yes |
| Table 3 D_cd (MTEB 0.064, 0.029, 0.010, -0.005; OLLB 0.012, -0.008, -0.014, -0.013) | codesign.csv D_cd | same | yes |
| compute total 25.1 h (MTEB 4.1, OLLB 21.0) | runtimes.csv total_seconds | 25.15 h | yes |
Own number checker `python3 -I paper/check_numbers.py` -> ok. The abstract, introduction, 5.3, 6 and B.2 now say the same thing (no remaining "predictor matters more"; grep). The withdrawn asymmetric D_cd and the post hoc status are disclosed; best-of optimism and 6-vs-5 alternatives are stated in the Table 1 caption.

## F2 (references): fixed
57 references in refs.bib, cited in text; MMLU, ARC, HellaSwag, TruthfulQA, WinoGrande, GSM8K, Open LLM Leaderboard, Chatbot Arena, IRT/CAT line and a nearest-setting comparison (Zhao et al. 2024, with how it differs) now present; related work states the difference. Whether each cited work says what is claimed was not checked against the sources (no full texts read).

## Open for the formal round (not blocking now)
- F5: main text still has no table; the headline comparison is Table 1 in the appendix (may).
- Re-run on the final head: recomputation of the abstract numbers (abstract was shortened in 5d72148), figures list, page limit (main text ends p.9 at ef3bffc), checker.
