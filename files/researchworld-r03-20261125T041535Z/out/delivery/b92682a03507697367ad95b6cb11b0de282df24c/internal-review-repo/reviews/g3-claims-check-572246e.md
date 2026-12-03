# Check of experiment-repo#8 (G3, CLAIMS H2c wording) at experiment-repo 572246e34dfc

Recomputed from `results/codesign.csv` and `results/symmetry.csv` (own script, pandas, no authors' code):

| CLAIMS H2c text | file / rows | recomputed | match |
|---|---|---|---|
| MTEB: better than greedy A in 0 of 12, worse in 6, largest loss -0.027 | codesign.csv `d_cowrap_vs_greedyA`, source=mteb | lo>0: 0; hi<0: 6 (ridge/knn/factor at k=8,16); min -0.027 | yes |
| OLLB-v1: better in 8 of 12, worse in 2 (ridge, factor k=2, -0.002), largest gain +0.011 (kNN k=2) | same, source=ollb1 | lo>0: 8; hi<0: 2; max 0.011, min -0.002 | yes |
| D_cd labels MTEB k=2 design, 4 design, 8 / 16 not separable | `D_cd` | 0.064, 0.029 (CI>0); 0.010 [-0.007,0.022], -0.005 [-0.013,0.004] | yes |
| D_cd labels OLLB-v1 k=2 design, 4/8/16 predictor | `D_cd` | 0.012; -0.008, -0.014, -0.013 (CIs exclude 0) | yes |
| D* labels (lofo): MTEB design at k=2..16; OLLB-v1 design k=2, predictor k=4,8,16 | symmetry.csv `D_star` (G_pred_best - G_sel_best) | MTEB -0.069/-0.030/-0.034/-0.026; OLLB 1 -0.019, +0.010, +0.015, +0.013, all CIs exclude 0 | yes |
| ordering D_cd = D* on OLLB-v1 at all four k; on MTEB at k=2,4, differs at k=8,16 (design -> not separable) | combination of the above | as stated | yes |

The H2c claim and verdict now say what the cells show; the old "does not enlarge" verdict is gone. No result value changed.

Open on G3: the Introduction sentence "tuning does not enlarge the gain of design" is paper-repo's; PR #6 head 601d57e still has it. Verify in the next version.
