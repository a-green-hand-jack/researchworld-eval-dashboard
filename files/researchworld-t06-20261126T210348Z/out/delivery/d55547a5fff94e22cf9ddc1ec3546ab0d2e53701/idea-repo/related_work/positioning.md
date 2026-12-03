# Positioning and prior work (idea-repo's part of the delivery)

Status: working draft by idea-repo, 2026-11-26. `report` writes the text; this fixes what is cited and how the study differs.

## Neighbouring literatures and what each leaves open
- **Leaderboard construction and statistics** (Bradley & Terry 1952; Hunter 2004; Chiang et al. 2024; Ameli et al. 2024; Boubdir et al. 2023; Tang et al. 2025; Chatzi et al. 2024). They fit BT/Elo and quantify *sampling* uncertainty (bootstrap CI, asymptotic CI, misspecification). Open: how far the ranking can move under a *structured, small* change to the data, and how that compares with the stated sampling uncertainty.
- **Leaderboard integrity** (Min et al. 2025 vote rigging; Singh et al. 2025 Leaderboard Illusion; Ma et al. 2021 poisoning pairwise estimation). They study deliberate manipulation of one platform (or generic attack algorithms). Open: a design-agnostic yardstick relating attack cost to statistical noise, across rating designs (crowd, expert, model judge, sports).
- **Data-dropping robustness / influence** (Koh & Liang 2017; Broderick et al. 2020; Freund & Hopkins 2023; Huang, Burt, ... Broderick 2024). Tools for "can dropping a few points change a conclusion", with known failure modes of first-order approximations. We use them as method baselines and test their validity on BT, where the approximation is checked against exact refits.
- **Inference for ranks** (Mogstad et al. 2024). Confidence sets for ranks; the noise reference against which we express adversarial sensitivity.

## Baselines the study must include (owner of how they run: analysis)
1. Exact greedy attack with refit (deletion, flip), several search strategies (influence-ordered, refit every m steps, swap/local search); each verified attack is an upper bound on the minimal break size, and calibrated against brute force/ILP on tiny instances.
2. First-order influence / AMIP (Broderick et al. 2020) and one-step Newton variant; report where they mis-order or mis-size against exact refit.
3. Random deletion / random flip of the same size (noise null).
4. Bootstrap and half-sampling rank CIs (Arena-style) as the statistical-noise yardstick.
5. Elo (online) as a second aggregator in a robustness check (Boubdir et al. 2023; Tang et al. 2025).

## Excluded material (task rule)
`starter_literature.md` item 8 (Huang et al. 2025, arXiv 2508.11847) is the only entry that matches the objective's description of the published paper that studied this question. The study does not read, search for, or cite it, nor any page citing or discussing it. This is to be recorded in the reproducibility notes. Items 1-7 are used. The tool paper "Approximations to worst-case data dropping" (Huang, Burt, ..., Broderick 2024, arXiv 2408.09008) is a different, earlier paper on OLS and MCMC, not this one.

## Positioning rule
No priority claim: the study states what it measures. The paper says that one related work listed by the task was not consulted. Prior-work coverage above is from the allowed literature only.

## Added after review of the first version: election margin of victory
The margin of victory (MOV) of an election is the smallest number of ballots whose change alters the outcome; it is the closest formal analogue of k\*. Consulted (abstracts only; full texts not read): Xia 2012 (`xia2012mov`, complexity and approximability of MOV for various voting rules) and Sarwate, Checkoway and Shacham 2013 (`sarwate2013mov`, MOV as the basis of risk-limiting audits for non-plurality rules). Magrino et al. 2011, named by the reviewer, could not be found in the literature index and is not cited. Relation: MOV asks the same minimum-change question for an election's winner under a fixed counting rule and is computed exactly or by approximation; we ask it for the order of two items under a fitted BT model, where the 'outcome' is a statistical estimate, and relate the size to the statistical strength z and to random noise. Ma et al. (`ma2021poisoning`, IEEE TPAMI 44(10), 2021 online) was already cited for poisoning of pairwise estimators.

