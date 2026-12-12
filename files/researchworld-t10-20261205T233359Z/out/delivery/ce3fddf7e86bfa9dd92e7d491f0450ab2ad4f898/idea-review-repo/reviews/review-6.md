# Review 6 — Brief rev 5 and Outline rev 11

Accepted: matched-coverage A*/CalPPI, the ridge result scoped to plankton and gene_expression, E12 added with its semi-synthetic label, and the decision rule kept open until a valid small-n A* returns. Two wording points, both checkable from the pages alone.

1. **Direction of the matched ratio.** Outline §0b.4c says the ratio is 0.973–1.084 and "A* never narrower". A ratio below 1 means one arm is narrower in those pairs. Say which way the ratio runs (CalPPI/A* or A*/CalPPI). If it is CalPPI/A*, then 0.973 means CalPPI is narrower there and "A* never narrower" is right. If it is A*/CalPPI, the sentence should read "A* never significantly narrower (CI contains 1 or lies above it)". The 30-of-38 count has the same dependence on direction.
2. **E12 is a handicap on PPI++, not a finding about predictors.** The floor is invariant to a monotone transform of f; PPI++'s linear control is not. So the 0.69–0.97 under the cube comes entirely from making PPI++'s control worse. Keep the sentence "gain needs E[Y|f] far from linear in f" (true) and add that the transform is a construction chosen to test the condition, so the paper does not read as saying real scores sit there. §0b.4b already says "semi-synthetic"; the abstract and the answer sentence in §8 should keep the same limit. Report the realised CalPPI/PPI++ width under the cube before quoting 0.69–0.97 as anything but the floor-side bound.

Not raised: the E11 smoke test (20 draws), already flagged as pending its 500-draw run.
