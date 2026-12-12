# Generated exhibits

These are figure/table contents, not floats. `manuscript/paper.tex` builds from the repository root. Use vector PDFs at their listed native widths, and `\input{exhibits/...tex}` after the corresponding table caption, at normal size, with `booktabs`. The report provides float labels, first callouts and final placement.

## Real same-winner replay and search sensitivity

All of these exhibits use analysis revision `054c1dc2ef8b3ac3ba2fba3bc69ae373b3b64f1a`, from `reproduction/artifacts/real/{r_gap_summary.json,r_gap_draws.parquet,search_ids.parquet}`; see `reproduction/artifacts/checks/verify-real-gap.json` for the independent full replay on the scored matrix. Read these as results on the fixed MMLU-Pro panels for the locked Qwen2.5-0.5B-Instruct bank, not uncertainty over new panels, LLMs, or prompt banks.

| Include path | Suggested caption text / reading scope |
|---|---|
| `exhibits/same_winner.pdf` (5.5 in) | **Most of the apparent gain comes from reusing the search questions.** A: means on search $S$ (64 questions from the 768-question reservoir $E$), the full reservoir, and the 1,536 separately sealed fresh questions $F$, for the *same* winner of each of 12,000 search replays over 16 prompts. The three signed means decompose $D_S-D_F$ into $D_S-D_E$ and $D_E-D_F$. Dots show means, short whiskers pointwise 95% Monte Carlo intervals over paired search lotteries, pale spans 5th–95th percentiles of individual replay gaps. B: strict point calls above +2 pp, not inferential audit actions. All outcomes are known; bold entries count search/fresh endpoints, smaller counts split each cell by the evaluator-only reservoir call. All 9,312 apparent promotions fall below the threshold already on $E$ (`100`); no candidate in the 16-prompt primary bank clears +2 pp on $F$ (best gain 29/1,536 = 1.888 pp). Of the 2,688 draws in `000`, 1,597 select the incumbent. |
| `exhibits/same_winner_scores.tex` | **Absolute accuracy and gain for the frozen winner and incumbent control.** 12,000 matched 64-question search lotteries per group. Absolute accuracy levels are in %, all gain levels and differences are in pp. Brackets are pointwise 95% Monte Carlo *t* intervals over lotteries on these fixed panels. With only the incumbent in the bank ($K=1$), gain is identically zero and its two census accuracies are fixed across lotteries. |
| `exhibits/search_grid.pdf` (2.75 in) | **Real reuse optimism grows with candidate count and shrinks with more search questions in the tested grid.** Cells show mean search-minus-reservoir gain for the same selected winner in each cell, across 12,000 paired lotteries (prompt set and question-set prefixes are nested). An outline denotes $n=64$, $K=16$. The selected winner can change across cells. Paired contrasts and exact winner-switch counts are in the appendix, not inferred from rounded labels. If placed alongside `mechanism_controls.pdf`, preserve both at 2.75 in (`\\includegraphics` boxes adjacent with `%` on the first line or `\\hfill` without interword glue). |
| `exhibits/search_paired_questions.tex`, `exhibits/search_paired_prompts.tex` | **Paired changes for adjacent search sizes, or adjacent candidate prefixes, holding the other factor fixed.** Larger setting minus smaller in mean reuse optimism, paired on the same search replay. Intervals are pointwise 95% Monte Carlo *t* intervals. `Switched` is the number of changed winners among paired replays, not instability under a fresh sample at the same setting. |
| `exhibits/search_grid_context.tex` | **Skill spread and correctness disagreement in each candidate prefix.** Accuracy range is largest minus smallest accuracy among the $K$ candidates. Mean disagreement averages the fraction of questions with different correctness over all distinct unordered candidate pairs, separately on $E$ and $F$, and is undefined for $K=1$. These are descriptive contexts, not attributions of the real gap. |

Real point decision support: 1,413/12,000 replay winners have strictly positive search gain and strictly negative fresh gain (a 0 is not a sign reversal); identity wins are 1,597/12,000. No fresh truth is actionable at the chosen threshold, so correct-promotion *power* is **not estimable here**; do not label it 0%. The two distinct gap components and the absolute analog should be kept in the prose; transfer offsets some selected-gain optimism while adding to the absolute score gap. The observed paths do not establish a causal frame shift.

### Regenerate real replay exhibits

```sh
REV=054c1dc2ef8b3ac3ba2fba3bc69ae373b3b64f1a
OUT=$(mktemp -d)
for script in prepare_same_winner render_gap_table render_search_grid; do
  python3 "exhibits/scripts/$script.py" --gap-dir reproduction/artifacts/real \
    --analysis-revision "$REV" --out "$OUT"
done
python3 exhibits/scripts/render_same_winner.py "$OUT/same_winner.input.json" \
  "$OUT/same_winner.pdf" "$OUT/same_winner.observed.json"
python3 "$HOME/.agents/skills/figtab-statistical-displays/scripts/audit_panels.py" \
  "$OUT/same_winner.expected.json" "$OUT/same_winner.observed.json"
PYTHONPATH=exhibits/scripts python3 -c 'import sys; from pathlib import Path; from prepare_same_winner import load_json, verify_decision_artists; p=Path(sys.argv[1]); verify_decision_artists(load_json(p/"same_winner.expected.json"),load_json(p/"same_winner.observed.json"))' "$OUT"
for family in same_winner_scores/3 search_grid/1 search_paired/0 search_paired/2 search_grid_context/2; do
  stem=${family%/*}; digits=${family#*/}
  python3 "$HOME/.agents/skills/figtab-table-and-release/scripts/audit_cells.py" \
    "$OUT/$stem.expected.$digits.csv" "$OUT/$stem.observed.$digits.csv" --digits "$digits"
done
```

Exact results and verification: `exhibits/provenance/real_replay_review.md` and the companion ledgers.

### Threshold paths and decision resolution: real and simulated companions

| Include path | Suggested caption text / reading scope |
|---|---|
| `exhibits/search_threshold_paths.tex` | **Widening the bank reveals flips hidden by comparing only search and fresh calls.** Counts for all 12,000 matched 64-question search lotteries per bank. Bits in order $S/E/F$ indicate that the realized winner strictly exceeds +2 pp over the incumbent on that frame; otherwise zero. All bits are known. With 24 prompts, 599 winners clear the fresh threshold, all with 32 additional correct answers out of 1,536 fresh questions. Of these, 563 have path `101`: search and fresh agree on switching, but the evaluator-only reservoir does not. There are 36 `001`, 9,486 `100`, and 1,915 `000`. These are descriptive point calls, not actions of a fresh audit. Winners may change with bank size. |
| `exhibits/proxy_truth_actions.tex` | **At 256 winner queries, strong gains are much easier to resolve than gains just above the cutoff.** Helpful/stable synthetic regime, same itemwise incumbent cache and 2,000 common searches ($n=64$, $K=16$, 1,536 fresh questions per trial). Each triplet is promote / confidently decline / unresolved; the `Trials` column is the common denominator per bin. The lattice boundary is the highest gain that does not satisfy the strict +2 pp rule (30/1,536). Rows below the rule show attained false promotions; rows above show correct promotions and any false declines. These are selected winners, not planted candidates or the separate sizing confirmation. |

The planned joint action promotes 11/330 (3.33%, pointwise Wilson 95% [1.87%, 5.87%]) in $(2,5]$ pp and 266/278 (95.68%, [92.61%, 97.51%]) in $[8,12]$ pp. The 0/55 false promotions at the simulated boundary have Wilson upper limit 6.53%; zero observed is not zero risk. See unrounded bin-wise rates/intervals and separate source hashes in `provenance/{search_threshold_paths,proxy_truth_actions}.source.json`. The independent prospective sizing and the real benchmark calibration remain distinct experiments.

```sh
OUT=$(mktemp -d)
python3 exhibits/scripts/render_threshold_companions.py --artifacts reproduction/artifacts --out "$OUT" \
  --real-revision 054c1dc2ef8b3ac3ba2fba3bc69ae373b3b64f1a \
  --synthetic-revision 1506786bebc32a6fcda86e9ef64facb23d947e15
for stem in search_threshold_paths proxy_truth_actions; do
  python3 "$HOME/.agents/skills/figtab-table-and-release/scripts/audit_cells.py" \
    "$OUT/$stem.expected.0.csv" "$OUT/$stem.observed.0.csv" --digits 0
done
```

## Real matched reporting (primary comparison)

`exhibits/matched_audit.tex`, full text width. **Fresh reporting sharply reduces error for the selected winner.** Reports on 4,000 common real $n=64,K=16$ search replays and the same selected winner per replay (1,536 fresh questions). RMSE compares point reports to the exact fresh census. The top block uses only search scores: its reported intervals target the search/reservoir setting, so coverage on $F$ is diagnostic, not guaranteed. The bottom block has the itemwise incumbent outcomes already available and allows up to 256 winner queries (winner-only SRS subtracts just the incumbent total). Reported two-sided gain intervals are distinct from the directional action rules. In the cache block, subtracting the known incumbent constant makes point errors for absolute accuracy and gain identical. All cells use all 4,000 draws. Cite paired limits for any claimed comparison; overlapping marginal results are not evidence of equivalence.

Source analysis `cdbddfdf13fcc4017d8d046ac7083e26ea36a087`; `reproduction/artifacts/real/r_{search_reports,audit_draws}.parquet` and their manifests, `reproduction/artifacts/methods_real/summary.json`. Compare the 4,000 real report replays to the 12,000 in the separate score-gap exhibit; do not mix denominators. Regenerate with:

```sh
REV=cdbddfdf13fcc4017d8d046ac7083e26ea36a087
OUT=$(mktemp -d)
python3 exhibits/scripts/prepare_audit_table.py --artifacts reproduction/artifacts \
  --analysis-revision "$REV" --out "$OUT"
python3 exhibits/scripts/render_audit_table.py "$OUT/matched_audit.input.json" \
  "$OUT/matched_audit.tex" "$OUT/matched_audit.cells.csv"
python3 "$HOME/.agents/skills/figtab-table-and-release/scripts/audit_cells.py" \
  "$OUT/matched_audit.expected.csv" "$OUT/matched_audit.cells.csv" --digits 2
```

### Real point precision, actions, and equal total cost

These tables use the same verified analysis commit as `matched_audit.tex`. The first 4,000 lottery IDs of the primary real design match across methods (`R-MAIN` and `R-AUDIT128`); no primary winner is actionable. Correct-promotion power and false-decline-on-actionable rates are undefined, not zero. The tables report false promotion and resolution instead, with known-identity shortcuts disclosed.

| Include path | Suggested caption text / reading scope |
|---|---|
| `exhibits/real_matched_actions.tex` | **The decision rule moves more outcomes than the quotas.** Same 256 fresh winner queries and itemwise incumbent information. Counts among the 3,478 nonidentity replays, all nonactionable. A further 522/4,000 winners are the incumbent and receive a known decline in every row. Joint and component-wise directional rules act on the same observations within each allocation; they do not change the point estimate or two-sided width. Planned joint declines 558 nonidentity winners versus 89 with the component-wise rule, with 37 versus zero observed false promotions. Conditional power cannot be estimated (0 actionable winners). |
| `exhibits/real_matched_rmse.tex` | **Paired precision at common information and budget.** Gain RMSE saved (pp) by planned stratification relative to each same-cache peer; accuracy RMSE savings are identical. Brackets: pointwise 95% paired bootstrap over 4,000 fixed-panel replay IDs. The 0.5 pp practical margin is not reached versus proportional or winner-only SRS at either budget; the cached-paired-SRS contrast crosses 0.5 pp at $m=256$ and is larger at $m=128$. |
| `exhibits/real_fixed_cap.tex` | **Charging for a cache reverses the precision comparison at 1,792 real calls.** Same 4,000 selected winners; $m$ is winner questions for a planned audit or paired questions for SRS. With cache on hand, the 1,536-question census has zero design error (sub-resolution residual is floating-point arithmetic). Charging 1,536 calls to build it leaves 256 winner questions; uncached SRS scores up to 896 pairs. Gain RMSE reductions versus uncached SRS are +0.845 pp [0.824, 0.866] on hand and −0.906 pp [−0.949, −0.864] charging build (pointwise 95% paired replay bootstrap). Mean calls include charged startup and identity shortcuts; coverage/width refer to the two-sided gain interval. Action trade-offs are separate. |
| `exhibits/real_search_vs_fresh.tex` | **More information reduces error but does not uniformly reduce false actions.** Search-only RMSE minus planned RMSE (positive favors planned); promotion rate of planned joint minus search-only rule (negative means fewer promotions). All 4,000 are nonactionable. Search reuse is a *point call*, not a calibrated test; other search peers use interval bands. Real fresh scoring and incumbent information differ across blocks. Brackets: pointwise 95% paired bootstrap for RMSE, paired Monte Carlo action intervals (conservative exact discordance bounds if sparse). |
| `exhibits/real_reservoir_diagnostic.tex` | **Native and transport diagnostics for search-only coverage, in %.** 4,000 replays, same selected-winner absolute accuracy and gain. $E$ is native reservoir coverage and $F$ is coverage when the same reported intervals are checked against fresh truth; the latter is not a coverage guarantee. |
| `exhibits/real_audit128.tex` | **128-query stress at the same itemwise cache.** Accuracy and gain RMSE, interval coverage and width versus the fresh census; nominal counts are upper bounds since incumbent wins require zero additional cached scoring. |
| `exhibits/real_matched_actions_full.tex`, `exhibits/real_matched_action_pairs.tex` | **All matched cached actions and paired quotas/rule contrasts.** Count table excludes 522 identically known declines (counts sum to 3,478 per row). Contrast table uses all 4,000 paired nonactionable replays; differences are first minus second in pp, with pointwise 95% paired Monte Carlo *t* or conservative exact-discordance limits. Distinguish allocation effects at fixed rule from rule effects at fixed allocation. |
| `exhibits/real_fixed_cap_actions.tex`, `exhibits/real_fixed_cap_action_pairs.tex` | **Budget-matched decisions on the same real bank.** At the 1,792-call cap both uncached SRS rules use the exact same pairs, so the choice changes actions, not RMSE. Counts exclude 522 identically known declines; rate differences are planned joint minus the indicated SRS rule, in pp, paired over all 4,000 nonactionable replays with pointwise 95% limits. Cold planned has more correct declines than signed SRS but fewer than component-wise SRS, and more false promotions than either. Do not infer a single ranking over precision, false promotions and conclusive declines. |
| `exhibits/real_cost_caps.tex` | **Total-cost detail, including scalar and absolute-only baselines.** Separate caps of 256 and 1,792; $m$ is nominal winner questions or pairs and realized mean calls include charged build. No budget means not attempted, not a zero-cost result. A scalar is the exact same-frame total. Winner-only SRS without incumbent information has no gain output; an absolute census is possible at caps reaching 1,536. |
| `exhibits/real_fixed_search.tex` | **Fixed-search audit diagnostics (not pooled search outcomes).** Counts out of 1,000 rerandomized fresh audits separately per displayed fixed search and budget for the two stratified quotas. Both columns use the same winner on each row and $D_F=+1.302$ pp. False promotions use the joint directional rule; coverage concerns the separate two-sided gain interval. These selected searches do not estimate positive power or broad real calibration. |

Regenerate the real companion tables with `python3 exhibits/scripts/render_real_audit_details.py --artifacts reproduction/artifacts --analysis-revision "$REV" --out "$OUT"`. For each `real_*.expected.<d>.csv`, invoke `audit_cells.py` against the corresponding `.observed.<d>.csv` with `--digits <d>`. See `provenance/real_audit_review.md` for exact checks and `provenance/real_audit_details.source.json` for unrounded inputs, pair intervals and scope.

## Controlled search mechanism

`exhibits/mechanism_controls.pdf` is **2.75 in** wide, designed to sit beside the eventual real n/K panel or as an independent compact figure. Suggested caption: **Two mechanisms limit search reuse optimism.** Across 2,000 paired independent synthetic trials at 64 search questions and 16 prompts, circles show the reduction in mean search-minus-reservoir gain from copying instead of independently placing exact margin successes, raising the shared-answer probability from 0% to 90% at equal underlying skill, and replacing near ties with a clear best prompt at fixed coupling probability. Whiskers are pointwise 95% paired Monte Carlo intervals. The diamond is the hypergeometric analytic check for independent versus copied columns (each column 25% correct on the fixed-size reservoir); copied columns have exactly zero gain. These are controlled comparisons, not attributions for the real bank.

Source: analysis commit `85af8e43d6b6cf232b424183cfccef1ce47f77f2`, `reproduction/artifacts/synthetic/s_mechanism_{summary.json,draws.parquet,dependence.parquet}`. Render with `python3 exhibits/scripts/render_mechanism.py --synthetic reproduction/artifacts/synthetic --analysis-revision 85af8e43d6b6cf232b424183cfccef1ce47f77f2 --out "$OUT"` and audit the generated `mechanism_controls.expected.json` and `mechanism_controls.observed.json` with `audit_panels.py`.

## Controlled proxy and cost results (5.5 in for the figure)

These exhibits use analysis revision `1506786bebc32a6fcda86e9ef64facb23d947e15`, `reproduction/artifacts/methods_synthetic/summary.json`. Case inputs are under `reproduction/artifacts/synthetic/s_proxy_*.{json,parquet}` and `s_proxy_oracle_*.parquet`; see `reproduction/artifacts/checks/verify-synthetic-proxy.json` and the exact keys and hashes under `provenance/`. These exhibits are **simulation results**, not MMLU-Pro results. The old `proxy_allocation.pdf` (script and recipe in `paper-repo` at `fa2c41ab2b95`) supports the earlier draft only. For Outline v0.4, use `proxy_allocation_peers.pdf` and its updated caption.

| Include path | Suggested caption text / reading scope |
|---|---|
| `exhibits/proxy_allocation_peers.pdf` | **With an informative, stable incumbent, the strongest same-cache peers are close.** Gain RMSE saved by planned stratification at 256 winner queries, on 2,000 paired trials per regime (64 search questions, 16 candidates). Positive means lower RMSE for the planned audit. In A, the circle compares paired SRS using the same full incumbent cache; the triangle compares winner SRS using only the exact incumbent total. The dotted line marks the 0.5 pp practical margin. In B (finer scale), the circle compares proportional stratification; the diamond shows evaluator-only proportional-minus-oracle headroom (difference in square roots of average exact design variances, not observed error). Whiskers are pointwise paired 95% trial-bootstrap intervals. Within a regime all methods report the same selected winner; across regimes the simulated search is rerun, so changes reflect the whole workflow and W may change. Stable/swapped refer to the correspondence of within-stratum rates from search to fresh. |
| `exhibits/proxy_cost_fixed.tex` | **Charging for the cache reverses the comparison at a fixed 1,792-call cap.** Helpful/stable regime with 2,000 matched simulated winners and 1,536 fresh questions per trial. With the full incumbent cache available, the winner can be scored on all 1,536 questions; charging for the cache consumes 1,536 calls, leaving 256 winner queries. Uncached SRS can score 896 pairs. Paired gain-RMSE reductions over uncached SRS are +0.64 pp [0.62, 0.67] on hand and −0.84 pp [−0.89, −0.78] with build charged (pointwise 95% paired trial bootstrap). The on-hand census has zero design error; residuals below 0.01 pp are numerical. Mean calls include startup where charged and can be below planned calls due to incumbent identity. Coverage and width refer to reported two-sided gain intervals; refer to the paired-rule promotion and full action tables for decisions. |
| `exhibits/proxy_cost.tex` | **Workflow precision at two shared caps.** Helpful/stable regime, 2,000 simulated selected winners, each evaluated on 1,536 fresh questions shared across workflows within the trial. At equal total call caps of 256 and 1,792, `m` is the nominal number of winner questions (or pairs for paired SRS); mean calls include newly acquiring the incumbent when charged, and account for identity shortcuts. An exact scalar is for this same frame. Coverage and width refer to the reported two-sided gain interval; the absolute-only winner SRS has no gain interval and reaches a census when the cap permits it. At 256 calls with the cache on hand, the paired gain RMSE advantage over uncached paired SRS is +0.94 pp [0.85, 1.03]; at 1,792 calls including a cold build it is −0.84 pp [−0.89, −0.78]. Brackets: pointwise paired 95% trial-bootstrap intervals. Values below 0.01 pp at a census reflect floating-point representation; the census has no sampling error. |
| `exhibits/proxy_cost_promotion.tex` | **At a common cap, charging for the cache reverses the correct-promotion comparison under either paired-SRS rule.** Planned stratification with the joint rule versus uncached paired SRS under signed-count or component-wise actions, on the same 1,139 actionable trials in the informative/stable simulation. $\Delta$ is joint minus paired SRS as a rate difference (percentage points), with pointwise paired 95% Monte Carlo *t* intervals across trials. The 1,792-call comparison has 1,536 questions (on hand), 256 questions (build charged), or 896 pairs (uncached). The separate 256-call comparison has 256 winner questions or 128 pairs; there is no feasible cold build at this cap. In the 861 nonactionable trials, neither workflow falsely promoted in these contrasts (difference 0 pp; pointwise 95% paired sparse interval [−0.51, +0.51] pp, Bonferroni combination of exact discordance intervals). The two SRS rules use the same samples, point estimates, intervals and costs; changing the action rule does not change RMSE. |
| `exhibits/proxy_cost_actions.tex` | **All action counts at equal total caps.** The same informative/stable trials and workflows as the cost table, partitioned by the frozen winner's exact gain (strictly above 2 pp, or not). Planned stratification uses the joint rule; the two uncached paired SRS rows apply the signed-count or component-wise rule to the same data; scalar SRS uses a single hypergeometric tail. Counts show both directional errors and unresolved decisions; the methods' two-sided intervals do not define these actions. |

The main proxy comparison conditions on common incumbent information and compares at equal winner-call budgets. The cost exhibits compare at equal **total allowed** calls, not equal winner sample sizes or actual spent calls; do not pool these slices. The machine-readable analysis outputs retain all weak, informative, swapped and inverted regimes, actual build and scoring calls, all scheduled budgets, and alternative actions and support.

## Regenerate and audit

Run from the repository root with Python 3.11 and the analysis environment (NumPy/SciPy/PyArrow); exhibit rendering used Matplotlib 3.11.2. It needs already-generated audit results, not more model calls. Use the exact analysis revision identified in the exhibit sidecars.

```sh
OUT=$(mktemp -d)
python3 exhibits/scripts/render_proxy.py --artifacts reproduction/artifacts \
  --analysis-revision 1506786bebc32a6fcda86e9ef64facb23d947e15 --out "$OUT"
python3 exhibits/scripts/render_proxy_cost.py --artifacts reproduction/artifacts \
  --analysis-revision 1506786bebc32a6fcda86e9ef64facb23d947e15 --out "$OUT"
SKILLS="$HOME/.agents/skills"
python3 "$SKILLS/figtab-statistical-displays/scripts/audit_panels.py" \
  "$OUT/proxy_allocation_peers.expected.json" "$OUT/proxy_allocation_peers.observed.json"
for family in proxy_cost/0 proxy_cost/2 proxy_cost_fixed/0 proxy_cost_fixed/2 proxy_cost_actions/0 proxy_cost_promotion/0 proxy_cost_promotion/2; do
  name=${family%/*}; digits=${family#*/}
  python3 "$SKILLS/figtab-table-and-release/scripts/audit_cells.py" \
    "$OUT/$name.expected.$digits.csv" "$OUT/$name.observed.$digits.csv" --digits "$digits"
done
```

See `provenance/proxy_review.md` for standalone audits and `provenance/placed_205fea3.md` for the official draft with primary real and synthetic exhibits. Reinspect the final candidate, including any added companion tables, before release sign-off.
