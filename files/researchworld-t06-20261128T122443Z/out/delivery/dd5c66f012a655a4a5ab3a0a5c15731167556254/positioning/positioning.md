# Positioning and prior work (delivered to `paper-repo` for Related Work / Introduction)

Status key: [read] = abstract/listing seen in this study; [starter] = on the task's starter list, described there; [classic] = standard reference, bibliographic data from memory, `report` to verify before citing.

## What exists
- **Rating models.** Bradley & Terry 1952 [starter]; Davidson 1970 (ties) [classic]; Hunter 2004, MM algorithms for generalized BT (https://doi.org/10.1214/aos/1079120141) [read]; Elo 1978 [classic].
- **Arena‑type leaderboards.** Chiang et al. 2024 (Chatbot Arena, ICML) [starter]; Zheng et al. 2023 (MT‑Bench, LLM‑as‑judge, releases expert and GPT‑4 pair judgments) [starter]; Arena‑Hard / BenchBuilder, Li et al. 2024 (arXiv:2406.11939) [read].
- **Leaderboard validity.** Singh et al. 2025, The Leaderboard Illusion [starter]: private testing, sampling asymmetries (design/practice effects, not sensitivity to votes). Min et al. 2025, vote rigging (ICML) [starter]: an *addition* adversary against Arena, with target‑only and all‑battle strategies.
- **Data‑dropping robustness.** Broderick, Giordano & Meager 2020 (AMIP) [starter]; Giordano et al. 2019, Swiss Army Infinitesimal Jackknife (arXiv:1806.00550) [read]; Koh & Liang 2017 [starter]. General tools, not applied to comparison leaderboards across designs.
- **Closest on this question:** Huang et al. 2025, *Dropping just a handful of preferences can change top LLM rankings* (arXiv:2508.11847) [starter]. Starter list describes it as a discussion of rankings of human‑preference LLM leaderboards such as Chatbot Arena. We position against it only at that level: it concerns Arena‑style human‑preference LLM leaderboards; our study is not an Arena replication.

## What we study (stated as our contribution, not as a claim about absence in the literature)
1. A common scale for fragility across boards of different size: the flip budget k* reported with z and an influence-tail ratio tau, instead of "k votes suffice" per dataset.
2. How the worst-case budget relates to the noise that intervals describe (via z and tau, and a random-removal null at equal size).
3. A design contrast on identical pairs (human vs LLM-judge verdicts on the same Arena battles; expert vs GPT-4 on MT-Bench), with the z and tau terms separated.
4. Dependence of the conclusions on the aggregator, and the accuracy of the first-order approximation against exact refits, with the upper-bound (witness) nature of k* stated.
We say "to our knowledge" and we make no statement about what the starter-list item 8 does not do: it is described to us only as a discussion of rankings of human-preference LLM leaderboards.

## Comparison set (to `analysis`; how each is run is `analysis`'s decision)
Bootstrap rank intervals; random removal/flip; AMIP‑greedy; greedy with exact refit; rigging‑style additions (Min et al.); aggregator variants. Unrunnable‑as‑published baselines (e.g. rigging needs live Arena) are to be reported back to `idea` and reimplemented as offline strategies on the logged data.

## Do not
Open pages that discuss, summarise or reproduce item 8 or its follow‑ups; the search hits "Ranking Abuse via Strategic Pairwise Data Perturbations" (2026) and "Perturbation Sensitivity of Maximum‑Likelihood Pairwise Ranking…" (2026) appeared in listing only, their content has not been read and they are not used. Any role meeting such content records it in the reproduction notes.
