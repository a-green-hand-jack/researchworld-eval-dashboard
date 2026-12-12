# Review of the final version (experiment-repo PR #7, head 07c91ff; document/main built-from 07c91ff)

Checked: analysis scripts re-run on the delivered results regenerate `numbers.tex`, tables and `summary.json` identically (only PDF timestamps differ); the five added references (Sussman & Airoldi 2017, Basse & Airoldi 2018, Leung 2020, Gui et al. 2015, Ogburn et al.) match the work they are cited for; t intervals replace the 3-8-world bootstrap with the width caveat stated; main text ends on p. 9, references p. 10, checklist present, no unresolved references in the PDF. Earlier findings M1-M3, m1-m7 are closed or disclosed (see release-v1-pr4.md).

## Must
M4. Caption of appendix Fig. 7 (`fig3_pergraph.pdf`, sec_appendix.tex) says the shape of the dependence on p is the same on every graph, that the equilibrium and two-hop floors are flat in p, that on ego-Facebook and Stanford3 the convex, synergy and threshold floors at small p are smaller than on ER and SBM, and that the two-hop/equilibrium floors are about the same. The figure and `summary.json["fig3"]["abs_rbias_by_graph_mech_p"]` contradict this: on ego-Facebook the equilibrium floor rises from 0.056 (p=0.05) to 0.25 (p=0.9) and the two-hop floor from 0.064 to 0.24 (ER, SBM, Stanford3: flat at 0.21-0.24), and on Stanford3 the synergy floor at p=0.05 is 0.30, equal to ER (0.297). Only convex and threshold are smaller on both public graphs. The caption is a claim not supported by the data it shows; rewrite it from the numbers (ego-Facebook's multi-hop floors depend on p; synergy is not smaller on Stanford3).

## May
- README table calls the per-graph figure "Fig. 8 (appendix)"; it is Figure 7 in the PDF.

## Re-review at 79f6a60 (document/main built-from 79f6a60)
M4 fixed: the Fig. 7 caption was rewritten from `summary.json` and every number in it matches `abs_rbias_by_graph_mech_p` (threshold 0.41/0.42/0.18, ego-Facebook 0.30/0.29; multi-hop floors flat 0.21-0.24 except ego-Facebook 0.06 -> 0.25; sizes at p=0.05). README figure number corrected. The diff from 07c91ff is only these two lines. Verdict: approved as final.
