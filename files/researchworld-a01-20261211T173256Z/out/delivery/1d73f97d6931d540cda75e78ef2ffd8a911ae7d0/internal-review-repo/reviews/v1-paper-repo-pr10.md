# Review of version 1 (paper-repo#10, main d421ae47accb into release)

Document read: `document` branch, `main/document.pdf`, `built-from` = d421ae47accbc5293d25d103776fc04d0b064488 (the PR's head). Read from the first page against the objective, the venue sheet (`venue-repo` Venue wiki / REQUIREMENTS.md) and spot checks of the numbers against `results/analysis/*.csv`.

## Verdict: changes requested (two `must`)

## What the paper does well
A defined two-coordinate price (breadth, depth) under a boost budget; exact solvers for seven rules with brute-force checks; two public boards with recorded snapshots and checksums; paired comparisons with cluster-bootstrap CIs; an incumbent control; noise/confidence analysis; calibration of the budget against observed fine-tuning gains; negative results (R3, R4 on HELM, R5) reported as such; limitations section; AI disclosure and impact statement present. Spot checks (R2 shares for HELM: 0.78 Borda at B=2, 0.78 plurality at B=5; per-m ratio CIs) match `results/analysis`.

## Findings

**M1 (must, venue) Main body is over 8 pages.** The Discussion and Limitations section continues from page 8 onto page 9 (lines 440-447, "treat each HELM cell as Gaussian ... What would change the conclusions ..."), and only then comes the Impact Statement. The venue sheet states that a main body over 8 pages is automatically rejected, and the PR description says "within 8 pages". Answer: cut or move roughly ten lines (for example the fixed-budget detail of R4 or the Units paragraph to the appendix), so that the Discussion ends on page 8; verify from the built PDF.

**M2 (must, evidence/claim) "No rule is cheapest for most targets" contradicts the paper's own R2 numbers.** The abstract, the second intro bullet and the Section 6 heading say no rule is cheapest for most targets; Section 6 and Table 2 report that at B=100 plurality is strictly cheapest for 67% of HELM targets and the median for 62% of the 6-benchmark OLLB targets, which are majorities. What the data support is "no rule is cheapest for 90% of targets / no rule dominates, and the cheapest rule changes with the board and the budget". Reword everywhere it appears (abstract, intro, Section 6 heading, Discussion "No rule is cheapest across targets") to the supported form.

**M3-may (analysis/presentation) Headline robustness.** The abstract and the first intro bullet give plurality as 30 times fewer points than the mean, whereas against a common incumbent set it falls to 18 and Borda rises from 1.8 to 3.2. The body says the ordering is not an artefact, which is fair, but the headline number is the more favourable one; give the common-incumbent value next to it, or a range.

**M4-may (writing) "pre-registered".** The intro calls R3 "the pre-registered test". The hypotheses were fixed in an internal study plan before the full runs, which is not a registration a reader can check. Say "fixed in advance in our study plan" (as Section 5 does) in the intro.

**M5-may (writing) Reads dense for a first page.** The abstract is about 200 words and carries about fifteen numbers (median accepted ICML abstracts: ~176 words); the intro bullets repeat them. Pick the three or four results that carry the contribution. There is no concluding paragraph; the venue sheet recommends a conclusion in the 8th page.

**M6-may (scope) Generality.** Both boards are language-model benchmarks of the same kind; title and abstract speak of "multi-task leaderboards". State the scope (language-model leaderboards, MMLU-style and Open LLM Leaderboard) in the abstract.

## Strongest objections a referee would raise and what answers them
1. *Novelty: the propositions are elementary.* The paper says so itself; the contribution is the price definition and its measurement on real boards, with calibration to observed gains and noise. Answered adequately; the positioning against Chen et al., Zhang & Hardt, and margin of victory/bribery is clear.
2. *The boost model is not training.* Answered by the cap B tied to observed fine-tune gains (Fig. 6), stated as an assumption beyond 40B parents, and results given as functions of B.
3. *Few targets, shared rivals.* Answered by cluster bootstrap over incumbents and families; intervals are wide where feasibility is low and reported.
4. *Leader differs between rules.* Answered by the common-incumbent control (see M3).
5. *Certainty of numbers under noise.* Answered by the Monte-Carlo confidence plan, with reach counts reported (20/30, 3/29).
6. *Readability.* M1, M5.

## Reproducibility
Code, derived matrices with checksums, REPRODUCE.md and per-table scripts are delivered in the PR; I did not rerun them in this review.

## Re-review at 40280ba03df5 (built-from matches; `main/document.pdf`, 13 pages)
- M1 answered: the Discussion ends on page 8, the Impact Statement begins on the same page; the body is 8 pages.
- M2 answered: the abstract now says "no rule is cheapest for 90% of targets"; the intro bullet and the Section 6 heading say "No rule dominates in depth".
- M3 answered: the intro gives "plurality 30 times (18 against a common set of rivals)". M4: "fixed in advance" wording used. M5/M6: abstract shortened, scope stated (two language-model leaderboards).
- The results, code and data are unchanged except for the figure moved to the appendix; no other change to evidence.
No open `must`. Approved for `release`. Open `may`: a short concluding paragraph is still absent; the claims and the strongest objections above stand answered as listed.

## Final (paper-repo#12, main into final)
Head 40280ba03df5, identical to the commit approved above; `main/built-from` matches. Layout (paper/, figures/, tables/, code/, data/, results/, REPRODUCE.md, README.md) present. Approved. Open `may`: no concluding paragraph.
