# Prior work and how the study relates to it

Provenance: items 1-11 of the supplied starter literature, plus entries whose title, venue/date and DOI/arXiv id were confirmed in OpenAlex during this turn (marked [v]). Author lists in `refs.bib` are abbreviated ("and others") where not yet re-checked; `paper-repo` should complete them from the DOI/arXiv record before delivery. Searches were by exact title of long-established works; no search was made for the paper the objective forbids, and none of its pages was seen.

## 1. Selection bias when the data that picks also scores (the statistical core)
- Optimizer's/winner's curse: Smith & Winkler 2006 [v]; Andrews-Kitagawa-McCloskey 2024 (inference on winners: conditional and hybrid intervals) -- we adapt these from "estimate of the selected coefficient" to "accuracy of the selected configuration" with item-level paired data.
- Model-selection bias in ML: Varma & Simon 2006 [v], Cawley & Talbot 2010 [v], Tibshirani & Tibshirani 2009 [v] (bias of the minimum CV error, estimated from the CV process itself -- closest in spirit to our trace-based correction).
- Data snooping / multiple comparison with best: White 2000 [v] (Reality Check), Hansen 2005 [v] (SPA), with max-statistic bootstrap theory from Chernozhukov-Chetverikov-Kato 2013; PoSI (Berk et al. 2013) for the idea of simultaneous coverage over the selection set.
- Adaptivity: Dwork et al. 2015, Blum & Hardt 2015 (Ladder), Feldman et al. 2019 [v] (the sqrt(k/n) worst case; better with many classes -- relevant to 10-option MMLU-Pro), Roelofs et al. 2019 [v] and Recht et al. 2019 [v] (empirically, test-set reuse overfitting is small on large benchmarks -- the claim we revisit for prompt search, where K evaluated on n is far larger relative to n).
**Relation:** these give the tools and the worst cases; none studies LLM prompt/program search, where K is large, configurations are strongly correlated through the shared model and items, the search is adaptive and noisy, and the item-level trace is available. We test which classical tool survives that setting.

## 2. Prompt sensitivity and optimisation in LLMs
- Sensitivity/spread across prompts: Sclar et al. 2024, Mizrahi et al. 2024 [v], Polo et al. 2024 (PromptEval). They estimate the *distribution* of performance across prompts; our quantity is the optimism of the *maximum* picked on the same items.
- Optimisers: APE (Zhou 2023 [v]), OPRO (Yang 2024 [v]), DSPy (Khattab 2023), MIPRO (Opsahl-Ong 2024), BAI prompt selection (Shi 2024), GEPA (Agrawal 2025 [v]). Typical practice: report the best score on the search/validation set or a fixed split. We use their search styles as the processes whose reports we audit; Shi et al.'s best-arm-identification search is also a baseline *search* strategy.
- True few-shot (Perez et al. 2021 [v]): selection on small validation sets overfits; closest LLM-side evidence, but pools are small and no reporting remedy is tested.
**Relation:** gap = no systematic, decomposed, conclusion-level measurement of reported-vs-fresh for realistic optimisers plus no validated reporting rule that needs only the trace.

## 3. Benchmark
MMLU-Pro (Wang et al. 2024): 10 options, 14 subjects, 12,032 test questions; lower chance level (10%) than MMLU and subject structure give a natural heterogeneity axis.

## Baselines the study must be compared with
See `Brief` wiki page ("Baselines and comparisons"). Sources: holdout/k-fold/nested CV (Varma-Simon, Cawley-Talbot), Tibshirani-Tibshirani correction, White/Hansen max-statistic bootstrap, Andrews et al. conditional/hybrid, Ladder, Shi et al. search; DSPy optimizers as the real tool.

## Added after idea review 1 (titles/DOIs confirmed in OpenAlex)
- Bates-Hastie-Tibshirani 2023 (what CV estimates; coverage of naive CIs) -- relevant to k-fold/nested baselines. Lei 2020 (CV with confidence: a set of competitive candidates accounting for test-sample uncertainty). Hansen-Lunde-Nason 2011 (Model Confidence Set) -- the set-valued counterpart of the max-t bound.
- Miller 2024 (super-population view, paired/clustered standard errors) -- our uncertainty conventions.
- Hyperband (Li et al.) / successive halving -- origin of the budget-allocation search baseline.
