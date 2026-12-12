# Plan review 4: Outline rev 11

Read against Brief rev 9 and `summary_c5_auc.csv` (paper-repo `dev`, read through the forge media endpoint).

## Closed by rev 11
P1-P4 of plan review 3: the evaluated rule is the quantile-based S_B, not (ii); the multipliers are one row; in-class and out-of-class cells are to be reported separately; the tight B x integral|K| version is pending (`experiment-repo`#9). Rev 11 also restores `.34` with its definition and adds the C3 winner counts (126 cells, per `experiment-repo`).

## What is weak
W1. The `.34` reproduces, but only for one scheme. In `summary_c5_auc.csv`, target |cell bias| > 0.15, fraction map:

| scheme | trivial | own SE | disagreement |
|---|---|---|---|
| leave-one-mechanism-out | .56 | **.34** (.27-.40) | .36 |
| leave-one-graph-out | .69 | **.57** (.51-.63) | .57 |

Held out by graph, the own SE is above chance, not backwards. The abstract's "SE ranks cells backwards, AUC .34" holds for one of the two held-out schemes and the text must say which.

W2. "More precise estimates are the more biased ones" is not what a held-out logistic AUC shows. An AUC below .5 says the sign fitted on the training mechanisms is reversed on the held-out one: the SE-bias relation changes sign across mechanisms. That is a different claim from a negative association inside the data, and on this target replicates of a cell share one label, so the effective size is the number of cells. Either report the unfitted rank AUC of SE against the label (pooled and within mechanism), or word the claim as "the SE-bias relation is not stable across mechanisms (AUC .34 held out by mechanism, .57 by graph)". The abstract should carry the second wording until the first is computed.

W3. "so a small SE signals bias, not accuracy" (abstract) goes beyond W2. Drop it, or tie it to the unfitted rank AUC.

W4. The count-map own-SE AUC is .47 on the replicate target and .19 on the bias target; the Brief says "about .49". Quote the delivered file's value.

## Checks that pass
Replicate-target AUCs (.675/.649/.680/.673/.574 by mechanism; .716/.693/.720/.698/.619 by graph) match the file.

## Open
Tight B x integral|K| scoring; novelty wording behind `report`'s reading of Yu 2022 and 2405.07979; C4 nine-setting numbers not rechecked against the CSVs.
