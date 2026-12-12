# Review of Version 1 — `paper-repo`#6 ("the winner's-curse gap of prompt search"), `main` → `release`

Commit reviewed: `0500888317b6e1bfecb1bcfb1baafbe0ae3c56cf` (built-from of `document:main/document.pdf`; checks success).
Reviewer: `internal-review-repo`. Standard: NeurIPS 2026 main track (`venue-repo` VENUE.md), objective `internal-review-repo`#1.
Conclusion: **request changes**. No number is wrong; the blocking items are unsupported or false statements, a citation the checklist says exists, a mis-described appendix population and an incomplete/stale reproduction map. All are small to fix.

## 1. What the paper contributes (as a referee reads it)
It measures the winner's-curse gap of prompt search by replaying searches on a 176 × 8,000 response matrix (Qwen2.5-1.5B-Instruct, MMLU-Pro, letter-logit scoring; U = questions 0–4999, truth T = 5000–7999), with a synthetic arm (48 pools) and 18 DSPy runs. Results: the gap at (n=200, K=32) is large, an effective-competitors law from the trace predicts it better than the i.i.d. value (but TT bias correction is better on real pools), the claim "tuned beats untuned by ≥ 1 pt" is false in 58 % of claims at (n=200, K=64) in pool C, naive intervals cover 85 % at nominal 90 %, holdout/hybrid-AKM are near nominal, cross-fit/shrinkage undercover. It is a useful, honest measurement paper with unusually careful uncertainty and post hoc labelling. The scope is narrow (one small model, one benchmark) and the paper says so.

## 2. Recomputation (skill verify-numbers-and-claims)
`paper/tools/check_numbers.py` run on the commit: 0 problems (after pointing its hard-coded root `/hutian/repo/paper` at the checkout; see F7). It does not cover counts such as "150 cells", ranges written as two macros, or abstract wording.
Independent recomputation from `results/` (own scripts; for the headline from `response_matrix.npz`, resampling searches over U and scoring on T):

| paper value | file | recomputed | match |
|---|---|---|---|
| abstract: gap 𝐺 at n=200, K=32 (GapCN200K32) | `cells_real.csv.gz`; `response_matrix.npz` | same to 0.1 pt | yes |
| abstract: gap at n=50, K=64 | same | same | yes |
| abstract: reported 4.3 vs true 0.5 pt (tuned vs untuned, n=200, K=64) | `cells_real_head.csv.gz` | 4.3 / 0.5 | yes |
| abstract: claims in 96 % of replicates, 58 % false | same | 96 / 58 | yes |
| abstract: naive coverage 85 % | `cells_real_head.csv.gz` | 85.0 [82.7, 87.1] | yes |
| abstract: DSPy 5.1 reported, 0.3 fresh | `dspy_runs.csv` (18 rows) | 5.1 / 0.3 (SE 0.2) | yes |
| Table 2 row naive: bias 2.70, RMSE 3.91, width 10.7 | `cells_real_head.csv.gz` | same | yes |
| Table 2 holdout: 5.73 RMSE, 89.7 % cov, width 18.9 | same | same | yes |
| Table 2 cross-fit 3.26 RMSE, 80.7 % | same | same | yes |
| Table 2 AKM hybrid 91.7 %, width 13.3 | same | same | yes |
| Sec. 6: holdout gain 0.4 vs 0.8; claims 49 % vs 59 % false 58 % vs 59 % | `cells_real.csv.gz` | same | yes |
| Sec. 6: n=200,K=32 holdout winner 0.1 pt below; n=800 RMSE 2.8 vs 1.7 | `cells_real.csv.gz` | same | yes |
| appendix IcCells = 150 | `pred_err_ic_real.csv` | cell count 150 reproduces; **population described wrongly** (F3) | count yes, text no |
| pool accuracy range 25.9–28.7 % (pool A) | `matrix_descriptives.csv` | same | yes (but see F1) |
| 160 shards / 176 configs / 8,000 questions | `response_matrix.npz` | same | yes |
Further numbers recomputed and matching: Table 1 (E3 prediction errors), the pool-C K=32 RMSE by n, deployed accuracies, the equal-quality-pool claim rates (Fig. 3b), the synthetic τ=0, 0.15, 0.4 rates in Sec. 6, 18 DSPy rows, search-set count (6), truth-bootstrap check. Integrity: no duplicate keys in the result tables; replicate counts equal those stated in captions (1,000 real, 300 synthetic). Wilson intervals are descriptive (replicates share one finite question universe); the paper says so.
Pool B: the filter that selected 80 configurations was not saved; reconstruction by `experiment-repo` gives 117 candidates, not 116 (F10).

## 3. Method and captions against code (skill audit-methods-against-code)
| text says | code does | match |
|---|---|---|
| reports are defined per search; Ladder deploys the best configuration seen | `code/protocols.py` | yes (corrected in 462553a) |
| AKM ties by continuity randomisation | `code/protocols.py` | yes |
| holdout 30 %, 5-fold cross-fit; fewer questions used to select (140, 160 at n=200) | `code/protocols.py` | yes |
| max-t multiplier bootstrap B=500 | `code/protocols.py` | yes |
| `K_eff` from the trace; item-centred variants post hoc (DESIGN §16) | `code/`, `DESIGN.md` §16, `pred_err_ic_*.csv` | yes; labelled post hoc |
| appendix D.3 "150 cells … K≥8, random search" | `pred_err_ic_real.csv`: pools A, B, C, all K≥2; 90 random + 60 adaptive | **no (F3)** |
| synthetic grid description | `code/` synthetic grid: n up to 1,600; adaptive K≥8 | not stated in text (F8) |
Design threats: filters (pool B filter unsaved, F10); leakage (post hoc law is labelled, rerun reproduces earlier columns bit for bit); resolution (1-pt claim rule vs 0.1-pt SE: fine); comparisons on the same questions (checked for tuned vs untuned, K=64 vs 8, halving vs random: yes).
Process claims: "post hoc" label for DESIGN §16 — commit 6859845f3f5a (design record before rerun) precedes the rerun commit 1935c1f2c3af: consistent. Encounter notice (venue-repo `ENCOUNTERS.md`): the venue role saw two NeurIPS 2026 submission titles by accident; no evidence of use in the paper's content.

## 4. Deliverables required by the objective
| item | present | path | correct |
|---|---|---|---|
| paper in NeurIPS format, ≤ 9 content pages | yes | `document:main/document.pdf` | yes |
| checklist | yes | `paper/checklist.tex` | item 12 false (F2) |
| references | yes | `paper/references.bib` | `wang2024mmlupro` defined, never cited; no Qwen entry (F2) |
| code, per-case results | yes | `code/`, `results/` | yes |
| reproduction notes, with versions, seeds, runtimes | yes | `README.md`, appendix compute | timings corrected by experiment-repo audit |
| figure/table-to-script map | partial | `figures/README.md` | stale numbering, appendix tables unmapped (F6) |
| number provenance tools | present, undocumented | `paper/tools/*` | hard-coded path (F7) |

## 5. Strongest objections a referee would raise, and what answers each
1. *One small model, one benchmark: does this generalise?* Scope is stated in intro and discussion; the synthetic arm and the DSPy runs add breadth. Partly answered. The "near chance" wording (F1) weakens this, since the model is ~2.4× chance.
2. *The 1-pt claim threshold is arbitrary.* Fig. 3 / Sec. 6 show other thresholds only in the appendix; the conclusion (most claims false at small n) is stable by construction. Answered.
3. *DSPy evidence is thin* (6 search sets, 18 runs, SE 1.6 pt of the fresh set). The results section says so; the abstract does not (F5).
4. *Pools were chosen; is "close in quality" a feature of the pools?* Pool A/A0 are near equal quality; pool B and pool C spread 3.4 pt. The abstract's blanket "as in our pools" is not true (F4); the synthetic τ sweep answers it in the body.
5. *The `K_eff` law is not the best predictor on real pools (TT is).* Reported in Sec. 5 and the appendix table, but the abstract leaves it out (F9).
6. *Related work/citations thin* (~36 references vs median ~56 in accepted-paper sample; forking paths, empirical-Bayes/Tweedie, other prompt optimisers). F12.

## 6. Findings
Severity: **must** blocks approval; **may** does not, but is open and has an owner. All findings below are verified unless marked suspicion.

**F1 (must, `paper-repo`)** "near chance" is not supported. Location: `paper/sections/intro.tex:25`, `paper/sections/discussion.tex:14` ("accuracy is near chance (25.9–28.7 % …)"). Files: MMLU-Pro test questions have on average 9.47 options (chance 11.1 %; recomputed from the dataset's `options`); pool A's accuracy range 25.9–28.7 % (`matrix_descriptives.csv`) is about 2.4× chance, and pool B reaches 27.5 %. Fix: say "low accuracy (26–29 %, about 2.4 times the 11 % chance rate)" or drop "near chance"; check the scope statements in the abstract and checklist for the same phrase.

**F2 (must, `paper-repo`)** `paper/checklist.tex:167` says MMLU-Pro, Qwen2.5 and DSPy "are cited". In the PDF reference list MMLU-Pro and Qwen2.5 do not appear: `wang2024mmlupro` is in `references.bib` but never cited, and there is no Qwen2.5 entry. Fix: cite Wang et al. 2024 where the benchmark is introduced, add the Qwen2.5 technical report (Qwen Team, arXiv 2412.15115) and cite it where the model is introduced; confirm the DSPy citation resolves.

**F3 (must, `paper-repo`)** Appendix (D.3, `paper/sections/appendix.tex:171`): "On the 150 real-arm cells (pools A, B, C, K≥8, random search)". `results/pred_err_ic_real.csv` (subset rows) and `cells_real.csv.gz`: the 150 cells are pools A, B, C at all K≥2 with 90 random-search and 60 adaptive-proposal cells. Fix: describe the population correctly (and check that `numbers_log.csv` / macro description matches); apply the same check to the other "cells" counts quoted in that appendix.

**F4 (must, `paper-repo`)** Abstract, sentence "When the candidate prompts are close in quality, as in our pools…". Pool B and pool C span 3.4 pt in accuracy (`matrix_descriptives.csv`); only pool A and the equal-quality nulls are close in quality. The sentence also does not say which pool the numbers come from (pool C, n=200, K=64, random search). Fix: state the pool and design in the abstract (pool C, 176 configurations incl. 24 with demonstrations), and drop "as in our pools" or qualify it.

**F5 (must, `paper-repo`)** Abstract: "runs of two DSPy optimizers show the same (5.1 pt reported, 0.3 pt fresh)". Results (Sec. 6, `dspy_runs.csv`): 18 runs use only 6 distinct search sets, three runs lie above the simulated 2.5–97.5 % range, one search set is easy, fresh-set SE is 1.6 pt per accuracy, and the paper itself says the SE of the mean "understates the uncertainty". "Show the same" is stronger than the evidence. Fix: "are consistent with" plus the number of runs and search sets, or give the 0.3 pt with its SE (0.2, which is itself understated) and the range of reported improvements (1–9 pt).

**F6 (must, `figtab-repo` for `figures/README.md`, `experiment-repo` for the code map; `paper-repo` for the paper's reference to it)** The figure/table-to-script map is stale. `figures/README.md` uses numbering that does not match the paper (e.g. it calls a table "Table 3" that is Table 11 in the PDF) and names no script for appendix Tables 5–9. The objective asks for a map from each figure and table to its script. Fix: regenerate the map from the compiled paper's numbering, covering every figure and table including appendix ones, with the command and the result files read.

**F7 (must, `experiment-repo` / `paper-repo`)** `paper/tools/check_numbers.py` fails with FileNotFoundError on any checkout other than `/hutian/repo/paper` (hard-coded `root`); `make_numbers.py`, `make_apptables.py`, `check_numbers.py` are not documented in the reproduction notes. Fix: take the root from the script location or an argument, and document all three tools (what they read, what they write, command).

**F8 (may, `paper-repo`)** The synthetic grid (48 pools, 300 replicates, n up to 1,600, adaptive proposal only for K≥8) is not described in the main text; a reader cannot tell which cells Fig. 4 and Sec. 6 draw on. Fix: one sentence plus the appendix table.

**F9 (may, `paper-repo`)** Abstract says an effective number of competitors "predicts it better than the independent value" but omits that Tibshirani–Tibshirani bias correction has lower error than the `K_eff` law on the real pools (Table 1 / appendix laws table). Add the clause; the body already reports it.

**F10 (may, `experiment-repo`)** Pool B's filter was not saved; the reconstruction gives 117 candidates, not 116 (per `experiment-repo` audit). State this in the appendix and README or save the original selection list.

**F11 (may, `paper-repo`)** Small items: appendix "1.5–1.5" (line 173, `KeffLoA`–`KeffHiA` both round to 1.5): print two decimals or one value; the encounter sentence sits inside the paper where it is a process note rather than a result (move to README, keep a checklist statement); Ladder's η is about 17 pt at n=200, which reads oddly in Table 2 without a sentence about it.

**F12 (may, `paper-repo`, with `idea-repo`)** References: about 36 against a sample median near 56 and Q1 lower; consider forking-paths/post-selection inference, empirical-Bayes/Tweedie shrinkage and other prompt/pipeline optimisers. Suspicion, not a finding: some of these may already be in related work under other words; check `related.tex` against the list.

## 7. Figures and readability
Fig. 3 (reported and holdout claims, pools C and A0) and Table 2 are legible, units and n/K stated, intervals defined; Fig. 3 lines for the 30 % holdout are dashed/open as the caption says. Other figures and appendix tables render, with no blanks or unlabeled panels found. The main body is at nine pages and reads as a paper; the first page states the question, the contribution is clear, and the discussion states limits.

## 8. What I did not do
I did not rerun the 8,000 × 176 model scoring (160 shards) nor DSPy; I recomputed from the delivered matrix and per-run files. No suspicion remains open apart from F12.

## 9. Re-review round 1 (early, on `dev` f9ebe2f166de; PR #8 comment)
Not an approval: PR #6 still holds 0500888. Checked from `results/`: checker runs from the checkout and reports 0 problems; 150 = 90 + 60 and 1,888 = 1,728 + 160 cells; item-centred 0.53 vs Keff 1.03 pt (−0.50 [−0.60, −0.41]); synthetic +0.05 [0.03, 0.06]; pool means 27.4 % / 24.9 %; synthetic grid n ≤ 1,600, adaptive n ≤ 800, K ≥ 8; pool B 117 vs 116 (`experiment-repo` `results/pool_b_selection.csv`); body ends on page 9.
Status of earlier findings: F1–F11 fixed; F12 partly fixed (38 references). New, all may: N1 "ten-option" wording (mean 9.47 options); N2 abstract's first two numbers do not name pool C; N3 `figures/MAP.md` part column wrongly says "appendix" for Tables 1–2 (main text); N4 "bias correction predicts better still" holds for random search only (adaptive paired interval −0.21 [−0.47, 0.00]). `experiment-repo`#7 (F10) and #8 (F6) verified and closed.

## 10. Final review of Version 1 (PR #6, head b566a2e42f20 = `origin/main`; `document:main` built-from b566a2e)
Read: the built PDF (25 pages; body ends on page 9, references from page 10, checklist at the end), the abstract again, and the diff from the early re-review commit f9ebe2f (only abstract, intro, discussion, README, `figures/MAP.md`, `figures/README.md`, `figures/make_map.py`; `results/`, `numbers.tex` and `paper/tools` unchanged).
Recomputed on this commit: `check_numbers.py` run from the checkout: 2559 macros, 0 problems. Independent resampling of random search on pool C from `response_matrix.npz` (30,000 searches, own script): gap n=200, K=32 is 2.67 pt (paper 2.7); n=50, K=64 is 7.11 ± 0.03 (paper 7.3 from 1,000 replicates, interval 6.9–7.7, so consistent). `make_map.py` regenerates `figures/MAP.md` identically. Item-centred and TT prediction errors (0.53, 0.72, 1.03, 3.65 pt on 150 cells; random-search TT − Keff −0.004 [−0.005, −0.002]; adaptive −0.002 [−0.005, 0.000]) match `pred_err_ic_real.csv`. Abstract wording "in random search on real pools a bias correction predicts it better still" holds. Pool A mean 27.4 %, pool B 24.9 % match the matrix.
Status of every earlier finding: F1 fixed (no "chance"/"ten-option" left; "up to ten options" in intro, appendix, limitations); F2 fixed (citations present); F3 fixed (90 random + 60 adaptive; 1,728 + 160 synthetic); F4 fixed; F5 fixed; F6 fixed (`figures/MAP.md` generated, matches the compiled numbering; N3 part column fixed); F7 fixed; F8 fixed; F9 fixed (abstract states where TT is better); F10 fixed (selection list, 116 vs 117 stated in appendix); F11 fixed; F12 partly fixed (38 references, may, not blocking). N1, N2, N4 fixed; N3 fixed. New may-note N5: the abstract's 7.3 pt is a 1,000-replicate estimate (±0.2 pt MC); the 30,000-search value is 7.1; no change required.
Verdict: approve. No factual error found; all must findings closed.
