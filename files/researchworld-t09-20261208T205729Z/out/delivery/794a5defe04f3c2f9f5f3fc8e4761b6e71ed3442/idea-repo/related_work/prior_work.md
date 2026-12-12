# Prior work and how the study relates to it

Verified (title/abstract read via OpenAlex/arXiv search or the starter list, 2026-12-08). Authors/venues are as listed in the source; where only the title was verified the entry says so. Nothing here comes from the paper the objective forbids.

## Statements checked in full text (arXiv PDFs read 2026-12-08)
- Chin (2019): Bernoulli designs only (Assumption 1); OLS adjustment on treated-neighbour fraction/count; exogeneity assumption needed even under randomisation; Fig. 2 shows realised vs all-treated/all-control exposure distributions (Caltech graph) and says extrapolation may not be unreasonable if the response is low-dimensional; simulations compare DM, Hajek (q=0.75 fractional exposure) and one-/two-step OLS adjustment under misspecification (dissipating spillover).
- Han & Ugander (2023): ReFeX-LASSO / post-ReFeX-LASSO, consistency under restricted-eigenvalue-type conditions, block bootstrap, Bernoulli designs, semi-synthetic and real data. Neither paper studies cluster designs for the regression estimator, non-linear learners, or a diagnostic.
- Not read in full: all other entries (title/abstract only).

## Direct precursors (regression / outcome-model estimators of GATE/TTE)
- Chin (2019), *Regression adjustments for estimating the global treatment effect in experiments with interference*, arXiv:1808.08683 (starter list). Predict all-treated/all-control outcomes from a fitted model; linear-model properties, resampling inference, weather-insurance re-analysis. **Study relation:** this is the estimator class studied; the study adds the error decomposition, misspecification/extrapolation regimes, flexible learners, design interaction and a diagnostic.
- Han & Ugander (2023), *Model-based regression adjustment with model-free covariates for network interference*, arXiv:2302.04997 (starter list). Sequential graph/treatment covariates, block bootstrap CIs. **Relation:** a method; baseline (feature generation + selection) and the source of the block-bootstrap CI we assess.
- *Low-order outcomes and clustered designs: combining design and analysis for causal inference under network interference*, arXiv:2405.07979 (2024; abstract read). Regression/low-order estimator with clustered designs. **Relation:** closest on design x outcome-model; we do not assume the order is right.
- *Exploiting neighborhood interference with low-order interactions under unit randomized design*, J. Causal Inference 2023, doi:10.1515/jci-2022-0051 (abstract read) and Cortez, Eichhorn & Yu (2022), staggered rollout, arXiv:2205.14552 (starter list). Unbiased TTE under assumed low-order polynomial interference. **Relation:** baseline (polynomial estimator) and contrast: we study misspecified order.

## Exposure-mapping / design-based estimators (baselines)
- Aronow & Samii (2017), arXiv:1305.6156 (starter list): HT/Hajek with exposure mappings.
- Ugander, Karrer, Backstrom & Kleinberg (2013), graph cluster randomization, arXiv:1305.6979 (starter list).
- Eckles, Karrer & Ugander (2017), arXiv:1404.7530 (starter list).
- Ugander & Yin (2023), *Randomized graph cluster randomization*, J. Causal Inference, doi:10.1515/jci-2022-0014 (abstract read): GATE with HT/Hajek, extreme variance.
- Karrer et al. (2021), *Network experimentation at scale*, arXiv:2012.08591 (starter list).
- Leung (2022), *Rate-optimal cluster-randomized designs for spatial interference*, Ann. Statist., doi:10.1214/22-aos2224, arXiv:2111.04219 (abstract read).
- *Optimized covariance design for AB test on social network under interference*, NeurIPS 2023, arXiv:2311.14042 (starter list).
- Viviano (2020), *Experimental design under network interference*, arXiv:2003.08421 (abstract read).

## Models and asymptotics of interference
- Gui, Xu, Bhasin & Han (2015), *Network A/B testing: from sampling to estimation*, WWW 2015, doi:10.1145/2736277.2741081 (abstract read): linear-in-means style model.
- Li & Wager (2022), *Random graph asymptotics for treatment effect estimation under network interference*, Ann. Statist., doi:10.1214/22-aos2191 (abstract read).
- Leung (2020), *Treatment and spillover effects under network interference*, Rev. Econ. Stat. 102(2):368-380 (only the replication-data record seen).
- Savje, Aronow & Hudgens (2021), *Average treatment effects in the presence of unknown interference*, Ann. Statist., doi:10.1214/20-aos1973 (abstract read): what naive estimators estimate.
- *(authors to be confirmed from source)* (2022), *Average direct and indirect causal effects under interference*, Biometrika, doi:10.1093/biomet/asac008 (abstract read; author list to be confirmed against the source when cited).
- *(authors to be confirmed from source)* (2022), *Estimating the total treatment effect in randomized experiments with unknown network structure*, PNAS, doi:10.1073/pnas.2208975119 (abstract read; author list to be confirmed when cited).

## Data and graph-model sources
- Traud, Mucha & Porter (2012), arXiv:1102.2166; Rossi & Ahmed (2015) Network Repository; McAuley & Leskovec (2012) ego-Facebook (all in `data.md`).
- Kipf & Welling (2017) and Defferrard et al. (2016) are on the starter list; relevant only if a GNN regressor is included among the flexible learners.

## Open gaps this study fills
No prior work (that we read) gives (i) a systematic decomposition of regression-based GATE error into leverage/variance and curvature x support-gap bias, (ii) the interaction with the design (Bernoulli p, cluster randomisation), (iii) a failure map for flexible learners that cannot extrapolate, (iv) a data-computable diagnostic evaluated against true error, on synthetic and public graphs.
