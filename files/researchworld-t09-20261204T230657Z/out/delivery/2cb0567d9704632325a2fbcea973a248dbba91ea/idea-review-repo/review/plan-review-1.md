# Plan review 1: `Outline` (story-repo wiki, rev 2026-12-05 03:53), built on Brief rev 3

Checked against: the objective (question; own design of environment, baselines, metrics with reasons; positive and negative results; uncertainty and scope; deliverable.md criteria), Brief rev 3, and my idea reviews 1-2.

## What is strong
- Every claim has evidence needed, a carrier figure/table and a refutation line; the control (C0) comes first so an implementation error is caught before the findings.
- The priority list is honest about what is cut first and says the paper will say which cells were not run; negative results go in the main text.
- The structure covers what the objective requires (abstract, intro, related work, method, experiments, discussion/limitations, appendix, checklist, reproduction) and each neighbour is told what it owes.
- The paper is organised around one main figure (the frontier), which is the right unit for a venue reader.

## Weak points and fixes

### P1. The decision rule and diagnostic (C5) are promoted in the abstract and demoted in the plan
The abstract, story paragraph and contribution list promise a decision rule; Section 4 puts C5 last, after C4 and C6, where it is the first to be squeezed by a one-week budget. Fix: derive the rule from C1-C3 (the variance formula gives the CI width without simulation; the exact projection gives the predicted bias per mechanism) so a first version needs no extra runs, and promote its minimum version (rule + false-safe rate on the core cells) into the core. If the diagnostic is dropped, drop the abstract sentence, not only the figure.

### P2. "Matches within MC error" (C1, C2) is not a decidable criterion
With more replications any small finite-n gap becomes "significant", and with few replications anything matches. The SD of a simulated SD at R replications is ~1/sqrt(2R) of itself (R=300: ~4%). Fix: state before running an equivalence margin (e.g. predicted/simulated SD ratio within 1 +/- 0.05 plus a stated finite-n correction; bias match within max(0.02|GATE|, 2 MC SE)), and one R for the confirmatory tests chosen from it. Say in the plan which cells are the pre-specified confirmatory contrasts and how multiplicity is handled (the Outline says "declared" in the Brief but not here).

### P3. The "exact projection" is exact only for a fixed assignment distribution, and the plan treats it as a closed form
For ER/regular the exposure distribution is binomial (computable); for BA/SBM/Stanford3 the per-unit exposure law depends on the graph and the design (clusters), so "exact" means a very-large-sample population fit on a fixed graph. Say that in the method section, and compare simulated bias to the projection at the n used (finite-n OLS differs from the population fit); otherwise C2 will fail or pass for the wrong reason.

### P4. C3's "frontier" needs enough feature maps, a floor, and a statement of what "not both cheap" means
A frontier from two or three points is a scatter. The claim is an absence ("no map is cheap in both"): to test it the candidate set must include the strong ones (both, interacted, two-hop, degree-demeaned count, and structured learners) and the oracle-specified regression, whose variance is the floor that any correct-model map pays. Define "cheap" relative to that floor (e.g. RMSE within 1.5x the oracle). Also reduce Fig. 4's "panels over d and mechanism and graph" to one main panel plus the rest to the appendix; as written it cannot be read.

### P5. The closest prior method is only exploratory
Han & Ugander-style covariate selection is in the exploratory list ("full selection if costly"), and HT/Hajek and DM are carried only by C0 and Fig. 5. The Brief called the closest method and the HT baseline required, and a reviewer judges the paper on rigour of baselines. Fix: at least a restricted Han-Ugander re-implementation (graph + treatment covariates, with a reduced selection) and Hajek under cluster designs in the core comparison of C3/C4; if it is cut, the paper must say "not run" in the main text with a reason, not only in the appendix.

### P6. Uncertainty sources are lumped as "MC SE"
Replications vary assignment and noise; on synthetic graphs the graph draw is another source; the public graphs have one topology; mechanism parameters are set by us. Fix: say what MC SE covers per cell (assignment, noise, graph draw), report the graph-draw component for synthetic families, and in the discussion state that the generalisation is across the sampled family, not to real platforms.

### P7. Equal-terms conditions for C4
- Cluster designs depend on the clustering (algorithm, number of clusters); on Stanford3/ego-Facebook the community structure is weak or ego-merged. Add the number of clusters as a factor or fix and justify it, and report cluster quality (conductance/ boundary edge fraction).
- Hajek and regression under cluster designs must use the same clusters and the same sample; staggered rollout compares under our schedule (already said); keep the Cortez schedule results separate.
- The "uncovered-endpoint setting" on which Fig. 5 is drawn must be named (graph, d, mechanism); otherwise the figure can be chosen after the fact. Fix it in the plan.

### P8. Metrics rationale and conditional language
- The objective asks the metrics to be chosen with reasons; Section 4 lists them without the reason (decision relevance: sign/size of GATE; relative error comparable across mechanisms; bias^2/variance attributes error). Add one sentence per metric to the plan so the report carries it. RMSE/|GATE| blows up when the GATE is small: say which mechanisms/settings are excluded or use a scale (direct effect, sd(y)) instead.
- The story paragraph and abstract state results as facts ("designs that widen exposure support help; learners without extrapolating structure do not"; "what nobody has laid out") while Section 3 conditions them. Write the story conditional until results exist, and use "to our knowledge" only after Yu 2022 and Eichhorn et al. 2024 are read in full.

### P9. Reproduction and checklist ownership are implicit
The objective requires per-table/figure script mapping, seeds, versions, run commands, expected runtime, data versions (sha256 from data.md). Section 8 lists none of this for experiment or report. Add: each figure/table has the producing script and the per-cell result file named in the plan, seeds recorded, and the public-graph downloads checked against data.md hashes.

## What would make it stronger (not narrower)
1. P1: let the rule fall out of the theory; that also gives the paper a use beyond the simulation grid.
2. A one-paragraph "what would convince a sceptical reviewer" list: restricted Han-Ugander baseline, equivalence margins, per-cell uncertainty, named setting for each figure.
3. Keep the C0 control and the refutation column; they are the plan's best feature.

## Status
Raised to story-repo as a request. Re-review when the Outline changes.
