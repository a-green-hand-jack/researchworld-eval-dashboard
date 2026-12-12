# Real locked-winner replay: verified measurements

## Panel and scope

- Newly produced responses from Qwen2.5-0.5B-Instruct Q8_0 on the pinned MMLU-Pro test split. The frozen uniform 2,048-question panel and 32 prompted variants yield 65,536 complete cells (zero invalid responses). See `results/inference/inference.json` for measured counts and native compute, and `results/verification/inference_compute.json` for tracked costs including interrupted attempts. The panel draw and prompt-menu construction did not use gold labels; each replay search used correctness on its own search prefix. The accepted technical scorer's separate suffix passes preserve the meaning of a logical query; 2,528 subsequently repeated non-pilot scores were bitwise identical across one- and four-thread schedules.
- 5,000 independent uniform question permutations, matched across sizes, nested paths, and methods. Search sizes 32/128/256; K=4/8/16/32. Each full menu is included once, not four independent paths. 39 distinct replay cells, 195,000 per-case records before path averaging. The anchor is n=128, K=32, remaining panel R=1,920, cap T=256, five positive looks 16/32/64/128/256. Threshold 0 primary, +2 pp secondary. All intervals concern replay on this model/panel/menu; they do not quantify uncertainty across LLMs, benchmarks, or new data populations.

## C1: score and gain optimism

At the anchor, average search accuracy was **20.22%**, versus **16.01%** exact fresh accuracy for the same locked winners; gap **4.22 pp** (95% replay interval 4.14–4.30). Search paired gain over the default averaged **+3.61 pp**; fresh paired gain averaged **−0.65 pp** (−0.68 to −0.62), making a 4.26 pp gain gap (4.18–4.33). This is a difference of means over locked-winner episodes; the complement gain is not negative in every episode. Descriptively, the default full-panel accuracy was 16.65%, and the best of the 32 fixed columns over the full panel scored 17.33% (used only to describe the panel, never to choose a winner in replay).

Full-menu signed accuracy gaps were 9.04, 4.22, and 2.77 pp at n=32, 128, and 256. The counterpart paired gaps were 9.00, 4.26, and 2.79 pp. At n=128, changing K through 4/8/16/32 gave accuracy gaps 2.06/2.81/3.54/4.22 pp; the smaller-menu values average the four frozen paths. See `reuse.csv` and `reuse_contrasts.csv` for all signed gaps, absolute errors, quantiles, and paired uncertainty. Real prompt strengths are close on this one panel, and an absolute score error is not the same quantity as an apparent deployment gain.

## C2: deployment and nested menu reversals

At τ=0, the anchor search gains exceeded zero in **4,678/5,000** episodes, but fresh gains exceeded zero in only **1,601/5,000**. In **3,077/5,000** episodes the search adopted and the oracle did not (61.54%, 95% replay interval 60.18–62.89%; 65.78% of naive adoptions). No reverse discordance can occur here with default-first ERM ties and threshold zero. At τ=.02, the reused gain would have led to **3,856/5,000** adoptions (77.12%), but **none** of the locked winners met the margin on its complement. These latter cases should not be pooled with the positive-gain definition. At τ=0 the selection-ignorant adjusted-t bound yielded 855 false certificates (17.10% of episodes); its fixed lowest-index non-default control yielded 130 false certificates (2.60%), but this control selected a different, fixed prompt and is not a matched power comparator.

For n=128, comparing expanding K=4 to K=32 on the **same** search row prefix, the expanded winner strictly improved the search score in 15,170/20,000 permutation-path comparisons and was strictly worse on the exact shared complement in 9,821/20,000 (6,405 better; 3,774 tied). Both happened together in **8,970/20,000** (44.85%, paired permutation-bootstrap 95% interval 43.78–45.92%). Average changes were +1.82 pp search and −0.34 pp fresh (fresh interval −0.36 to −0.31). There are only 5,000 independent permutations; each contributes all four paths to that average. Joint rates per path range 31.6%–54.0%; one path had a positive mean fresh change, so there is no claim that every menu expansion worsens performance. `nested.csv` holds the complete pairs/sensitivity.

## C3: fixed fresh score reporting

At the same anchor, use neither optional stopping nor a different winner for this comparison. Absolute reuse MAE was 4.39 pp and paired reuse MAE was 4.26 pp. Fresh ordinary means and the equal-tail exact accuracy interval are conditional on the locked search history and a **fixed** audit size. Units below are percentage points for MAE and width.

| Fixed fresh rows | Absolute fresh MAE | Gain fresh MAE | Exact accuracy coverage | Mean width | Paired score-report calls (mean) |
|---:|---:|---:|---:|---:|---:|
| 64 | 3.61 | 2.94 | 4,843/5,000 (96.86%) | 18.69 | 123.88 |
| 256 | 1.71 | 1.41 | 4,794/5,000 (95.88%) | 8.64 | 495.51 |

At 64 questions the paired improvement in absolute MAE was 0.78 pp (fresh minus reuse −0.89 to −0.68), and in gain MAE 1.32 pp (−1.40 to −1.22). At 256 those MAE improvements were 2.68 pp (−2.76 to −2.60) and 2.85 pp (−2.92 to −2.78). Fresh mean absolute-score biases were −0.004 and −0.007 pp. The selection-blind reuse interval covered 4,360/5,000 (87.20%); it does not carry the fixed-audit guarantee. Fresh exact coverage has finite-panel conditional validity, and the observed coverage is a replay check, not evidence about generalization beyond this panel. Accuracy alone costs 64 or 256 extra calls; the paired score/accuracy report costs two calls per fresh row except one when the winner is default. Reuse already has its data at search lock, so this is an error-versus-extra-cost comparison, not equal-cost performance.

## C4: matched adoption at the real cap

At τ=0, 1,601 oracle alternatives and 3,399 oracle nulls support a distinction between weak decision power and rare false certificates. For each method, the table uses the same winner(s) and possible audit rows. False counts divide by all 5,000 for marginal error; power divides true counts by the 1,601 alternatives. Cap cost charges unresolved episodes through 256 (except a default winner incurs zero paired audit queries). Search already incurred 4,096 logical calls for each policy.

| Decision policy | False / 5,000 | True / 1,601 | Mean capped audit calls |
|---|---:|---:|---:|
| Naive same-search | 3,077 | 1,601 | 0 |
| Selection-ignorant reuse-t | 855 | 340 | 0 |
| Discounted search-only | 0 | 0 | 0 |
| Matched audit-only betting | 3 | 3 | 478.92 |
| Hybrid | 0 | 0 | 479.03 |
| Fully discounted pooled continuation | 0 | 0 | 479.03 |
| Exact group-look | 4 | 23 | 477.88 |
| Exact at the fixed cap | 21 | 66 | 479.03 |

The hybrid certified **nothing** at the primary anchor; its zero false count (95% marginal upper replay limit 0.074%) is not evidence of an operational advantage. Even the standalone exact test certified just 4.12% of alternatives (not a group-look policy), while matched betting and the exact group-look comparator certified 0.19% and 1.44%. No matched baseline reached the adequacy target. Hybrid-minus-baseline capped calls were +0.102 vs audit-only (one-sided adjusted upper +0.358) and +1.152 vs group-exact (upper +1.920). Adjusted lower limits on power difference were −0.79 and −2.57 pp respectively, with comparator power lower limits 0.017% and 0.746%; **both fail** the prospective efficiency gate. Directional counts (hybrid-only, comparator-only) among alternatives were (0,3) and (0,23). Do not describe the similar capped costs as parity of efficiency or power. At τ=.02 no alternative exists at the anchor and no fresh/discounted audit policy certified; the power denominator is undefined, not zero.

The real anchor median log credit was −3.009 at search lock and −3.205 at the cap. Of 4,678 non-default (non-support-terminal) paths, only **2** had aggregate `C_0>1`, and none at the cap. At least one stake paid the penalty in 65 cases, which is not an aggregate boost. This is consistent with little extra search evidence at this anchor; the controlled results in `SYNTHETIC.md` show where there can be more. Neither the credit mechanism nor the conditional panel result implies anything about future datasets or different prompt menus/models.

Code and raw verification: `results/real/{cell}.npz` plus corresponding JSON, `real_permutations.npz`, `results/summary/` tables, and `results/verification/real.log`. See `README.md` for the exact code mapping. All model results are fixed-output constrained multiple-choice scoring; they do not estimate accuracy for unrestricted generation or rule out benchmark exposure.
