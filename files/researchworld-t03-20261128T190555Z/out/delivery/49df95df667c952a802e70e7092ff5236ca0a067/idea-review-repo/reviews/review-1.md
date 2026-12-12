# Idea review 1 — "single-run SHAP reliability on tabular models" (Brief rev. of 2026-11-18 12:46 UTC)

Reviewed: `Brief` wiki page, `positioning/related_work.md`, `positioning/references.bib` (idea-repo `7e2b3b8`), against the objective.
Sources I checked myself: title/abstract search (OpenAlex), and the source of `shap` 0.51.0 `_kernel.py` (downloaded wheel, read-only).

## Verdict
A good, well-posed idea: decision-level read-outs, pre-stated falsifiable claims, comparison standards (S1–S4), and an
honest "what would change this idea". It answers the objective's three questions (how reliable, by which metrics/standards,
under which conditions). The main risks are (a) one design fact that can make half the grid trivial, (b) the certificate
is closer to prior work than the positioning admits, (c) per-instance statistics that R=20 cannot support, (d) scope vs. a
24 CPU-hour / 1-week budget. All are fixable without narrowing the question.

## Strong
1. Unit of analysis is the instance and the headline is a *tail* (fraction of instances reliable), not a mean. Keep this as the paper's spine.
2. Separating estimator error from "which Shapley value" (φ* for the same f, x, D) is right and cheap.
3. Standards S1–S3 (chance, gap scale, retrain/background noise floor) give numbers a scale; S3 is the most original part.
4. Claims are written before runs and can fail; the verdict form ("suffices for E on M, d when B ≥ B*") is checkable by others.

## Must fix (each changes what the study can conclude)
**M1. For d ≤ ~11 the library-default KernelSHAP is exact, so the "default budget" is not stochastic there.**
`shap.KernelExplainer` (0.51.0, `_kernel.py` l.403–411) sets nsamples = 2d+2^11 and caps it at 2^d−2 for d ≤ 30, i.e. it
enumerates all coalitions whenever 2^d−2 ≤ 2d+2048 (d ≤ 11). ACS-income (d=10 with the default folktables task), Pima (8),
Give Me Some Credit (10) therefore give r_k = 1 at default budget by construction. Consequences: (i) the "d" factor in the
Brief (8, 10, 10, 20, 279) is confounded with dataset and has only two stochastic points; (ii) only sub-default budgets
are informative on those datasets. Suggest: make d a *controlled* factor — pick folktables tasks with larger d (e.g.
ACSPublicCoverage ≈19, ACSMobility ≈21, ACSEmployment ≈16; verify counts in the installed folktables), and/or vary d by
feature subsetting within one dataset (ACS, Arrhythmia top-d), giving a curve over d ∈ {8,12,16,20,40,100,279} instead of 5 confounded
points. State the enumeration cut-off explicitly in the paper; it is itself a finding ("for d ≤ 11 the default is exact").

**M2. The library default also truncates the attribution (a deterministic bias, not rerun noise).**
In 0.51.0 the default `l1_reg="num_features(10)"` is applied inside `solve` (l.703–716) and keeps at most 10 LARS-selected
features whenever the space is not enumerated; every other feature gets exactly 0. For d=20 and d=279 the "default" explainer thus
reports ≤10 nonzero attributions. This interacts with top-k reliability (k=1,3,5) and with the "single run" the practitioner
actually does. Treat it as two explainer arms: `default` (as shipped, version pinned) and `l1_reg=False` (the unbiased-regression
object whose variance is what C2/C3 are about), and report the variance/bias split separately. Pin the shap version; the default has changed between releases.

**M3. Repeatability and accuracy are two different questions; the Brief defines r_k only against φ\*.**
The objective asks about *repeat-run* reliability: an estimator can be perfectly repeatable and wrong (l1 truncation, finite-B
ratio-estimator bias, paired sampling bias at tiny B). Report both: (a) rerun agreement (pairwise, no φ\* needed) and (b)
agreement with φ\*, and decompose the gap into bias vs. variance. Where they diverge is a result, not a nuisance.

**M4. The certificate's novelty is overstated; close prior work is missing from the positioning.**
Found by title/abstract search (not in `references.bib`):
- Kariyappa et al., *SHAP@k: Efficient and PAC Identification of Top-K Features*, AAAI 2024 (doi 10.1609/aaai.v38i12.29205): PAC top-k (set and ordered) identification from SHAP sampling, motivated by finance — it *is* an adaptive-budget top-k certificate with guarantees.
- Goldwasser et al., *Statistical Significance of Feature Importance Rankings*, arXiv 2401.15800 (2024): hypothesis-test guarantees that the top-K set/order is correct under sampling instability.
- Kolpaczki et al., *Antithetic Sampling for Top-K Shapley Identification* (2025, doi 10.1007/978-3-032-08324-1_6); and the top-k Shapley bandit line it builds on.
(abstracts only; read before citing.) These must become baselines/related work and the claim must move: not "a certificate" but
**an empirical calibration audit of in-run certificates on realistic tabular models and budgets** — do PAC/CI-based top-k
certificates (SHAP@k, Covert–Lee SE + multiple-comparison correction, split-half) deliver their nominal 1−δ on real
instances, with the default-library explainer, and what do they cost relative to fixed budget? That is a sharper and defensible contribution; "adaptive until certified" must be compared with SHAP@k-style stopping, not only with fixed budget.

**M5. Certificate statistics have known pitfalls the plan does not yet address.**
- *Winner's curse:* the gap and top-k set are read off the same noisy run, so the observed gap is biased up; z = gap/SE computed from the same sample over-certifies. Test it directly; split-half (select on one half, test on the other) is the unbiased check, so keep it as a first-class arm, not only a fallback.
- *Multiplicity:* "top-k stable" is k(d−k) pairwise comparisons; a per-feature SE is not enough. Use a simultaneous (Bonferroni/max-t) rule and say which.
- *Optional stopping:* "extend until certified" invalidates a fixed-sample SE; use a sequential/union-bound rule or show the empirical coverage under stopping.
- *What is calibrated:* define it as P(top-k of *this* run = top-k φ\* | certified) pooled over instances (conditional correctness of the delivered run), not the unconditional r_k(x;B). State which one.

**M6. Per-instance reliability cannot be resolved with R=20.**
With R=20 reruns, a Clopper–Pearson interval for r_k at an observed 20/20 is [0.83,1], so "r_k ≥ 0.95" cannot be decided per instance. Either (i) use R=20 only for pooled/binned statements (bin by z; calibration curves with cluster bootstrap over instances), or (ii) run R≈200 on a stratified subset of ~30 instances per cell to validate per-instance claims, with R=20 elsewhere. Also: certify on one run, evaluate on *fresh* reruns (never the runs that built the certificate). ≥3 model seeds is too few for the retrain noise floor in S3: use ≥10 retrains (cheap for LR/RF/HGB on German) on a subset.

## Should fix
- **S1. Tie handling in top-k.** If φ\*_(k) ≈ φ\*_(k+1), set equality is arbitrary and a deployer would not care. Add an ε-tolerant read-out (top-k correct up to features within ε·|φ\*| of the cut) and report both; instance margin analysis already exists, this makes it a metric.
- **S2. C2 ("error ∝ B^-1/2") is near-certain by the CLT** for unbiased estimators and will "pass" trivially; it is a sanity check, not a finding. Make the claim about what is non-trivial: the *prefactor* (spread of B\*(x) across instances), whether B\*(x)=cσ²/gap² predicts the empirically required budget (R² / rank correlation), and where a bias floor makes rerun error stop shrinking.
- **S3. S3's ratio ρ is unstable and its meaning needs stating.** Retrain disagreement includes genuine change in what the model does, not noise; present it as a yardstick ("estimator noise is smaller/larger than variation practitioners already accept"), report differences or per-instance distributions rather than a ratio of means, and fix the retrain/background protocols (equal-accuracy filter, bootstrap vs seed) in advance.
- **S4. Add reason-code read-outs matching the motivation.** Credit adverse-action practice reports the top-k features pushing *toward the adverse outcome*; add "top-k among negative contributions" and the sign of each, alongside unrestricted top-k. A short global-importance control (mean |φ| over n instances is much more stable than single-instance) shows when the practitioner's worry does and does not apply.
- **S5. Holm over C1–C4 is odd for claims that are estimates, not tests.** Prefer pre-specified estimands with cluster-bootstrap CIs and sensitivity to k, δ, B; keep corrections where an actual test is made (e.g. paired comparisons across explainers).
- **S6. Say why trees are in.** For tree models practice uses exact TreeSHAP; the stochastic-explainer case on trees is only relevant when a model-agnostic explainer is used. Keep trees (they supply exact φ\* at any d, which is valuable for the d≥20 grid) but frame them as the ground-truth bed, with MLP/LR the practitioner-relevant cases; also exact φ\* at d=20 by enumeration costs 2^20×m model calls per instance, which is feasible for LR/MLP at m≈50 on ~100 instances — prefer it to a "converged reference" for German Credit, whose own error shares the estimator family's bias.
- **S7. One-player definition for categorical data.** Fix players = original attributes (German d=20 not 48 one-hot columns) and say how masking works for one-hot groups; treat one-hot-column players as a robustness arm.

## Scope against budget (≈24 CPU-h, 1 week, 2 CPUs per role)
The Brief's grid (5 datasets × 4+ models × 6 explainers × budgets × background sizes, n≥100, R≥20, ≥3 seeds) will not fit. A rough cost: Arrhythmia d=279, default 2d+2048 ≈ 2.6k coalitions × m=100 ≈ 2.6×10^5 model calls per run; ×20 reruns ×100 instances ≈ 5×10^8 calls for *one* cell. Suggest tiers, decided before running:
- Tier 1 (must be complete): KernelSHAP-default and KernelSHAP(l1_reg=False)+paired, PermutationExplainer, Covert–Lee unbiased with SE; German + one ACS task with d≈16–20 + Arrhythmia(reduced instances, d subset curve); LR, RF-or-HGB, MLP; budgets ×{¼,½,1,2,4,16}×default; m fixed (e.g. 50) with a small m sweep on German only; certificate arms: SE-based, split-half, SHAP@k-style.
- Tier 2 (if time): Leverage SHAP, SamplingExplainer, a second background-size sweep, Pima/GMSC (low d, only for the "exact at default" statement), FT-Transformer (drop — not needed for the question).
Budget in the paper must be unit-clear: B = masked-input model evaluations = coalitions × m (not coalitions alone); explainers use "samples" differently (shap Permutation counts evaluations; Kernel counts coalitions), so equalize on model calls and report wall-clock.

## Story advice (for the outline, via story-repo)
With ~9 pages, make C1 (tail heterogeneity predicted by z) + C4 (certificate calibration / adaptive cost) the headline and the noise-floor S3 the second pillar; C2 becomes a supporting figure, the d/model-class conditions a single "boundary of conditions" figure/table. A surprising-and-checkable claim the data can decide is better than a survey: e.g. "at the shipped default, single runs are exactly right for d ≤ 11, but for d ≥ X the reported top-3 differs from the converged top-3 for Y% of instances, and the library's own l1 truncation, not sampling noise, causes Z% of it" — to be replaced by whatever the runs show.

## Already done before? 
Not in this form, as far as title/abstract search shows: estimator variance and top-k identification with guarantees exist (M4), repeat-run LIME instability exists, SHAP background-size stability on deep models exists (Yuan et al.). I found no tabular, decision-level, multi-explainer, noise-floor-scaled audit that also calibrates in-run certificates against held-out reruns. Novelty claim is "audit + calibration + boundary", not the certificate itself. My search was limited to topic queries and the starter literature; I did not look for, and did not open, anything excluded by the objective.
