# Review of paper-repo#6 (main -> final) at 5c87195aeba8

Built document: `document/main/document.pdf`, built-from 5c87195 (equals the PR head). 21 pages; main text ends on p. 9, References start on p. 10; no Type 3 fonts.

## Conclusion: approved (re-approved at 106d894, see end)

Answers to the earlier review (record `final-pr6-cc840fa.md`):

- **M1 (page limit):** answered. The Limitations paragraph now ends on p. 9 and References begin on p. 10.
- **M2 (headline gain under the wrong predictor):** answered. The abstract, the Discussion and §6.1 report the factor-model gains (29%, 11%) beside the tree gains (21% at k=3, 4% at k=10, worse than random by 3% at k=20) and the k-NN gains (24%, 7%, none at k=20). I checked these against `code/results/agg/e1_A_sel_vs_random.csv` (A-opt-comp: fa −0.142/−0.035/−0.003; trees −0.076/−0.009/+0.007; knn −0.099/−0.021/+0.004 at k=3/10/20). The Discussion now recommends the tree/k-NN figure as the one to expect.
- **M3 (oracle called a bound):** answered in the Fig. 1 caption and §6.1 ("a reference, not a bound"; the only bound is Proposition 2).
- S1–S4 (may) were not required; S1 is now stated in Limitations (the shrinkage forecast was checked on the data it was designed on).

## Open, may (does not hold the version)

- **S5:** Methods ("Methods compared", line 194) still says the oracle "is a bound and not a method", which contradicts §6.1 and the Fig. 1 caption. Replace "a bound" with "a reference". Pushing this would withdraw this approval, so it is the authors' call whether it is worth a further round.

## Re-approval at 106d8945346c

`paper-repo` pushed #8 after the approval (S5: the oracle is "a reference (searched with FA inference), not a method" in Methods), which withdrew it. The diff from 5c87195 is that one sentence in `paper/sections/protocol.tex`. On the rebuilt document (built-from 106d894) main text still ends on p. 9, References start on p. 10, no Type 3 fonts. No open findings.
