# Positioning (idea-repo → paper-repo)

Verified by me: titles/abstracts of every source below were read (starter list or search); full text was not read except where noted, so the report role should check any claim about a source's content before the text relies on it.

* **Adaptive data analysis / leaderboards.** Dwork et al. (arXiv:1411.2664; arXiv:1506.02629) and Blum & Hardt (Ladder) guarantee validity for *queries to a holdout*; Roelofs et al. (NeurIPS 2019) find little adaptive overfitting on Kaggle leaderboards; Recht et al. find drops on a re-collected test set from shift. They address leaderboard reuse, not the correlation structure, adaptive item leakage and tiny-n regime of LLM prompt/pipeline search, and give no log-only report.
* **Post-selection / winners inference.** Berk et al. (regression); Andrews–Kitagawa–McCloskey (inference on winners, conditional and hybrid); Chernozhukov et al. (max of high-dimensional sums, multiplier bootstrap); Tibshirani & Tibshirani (min CV error bias); Ann. Stat. 2025 "A flexible defense against the winner's curse" (its abstract names ML best-model performance). We use them as methods and test them where their assumptions bend: dependent candidates, adaptive candidate generation, item leakage.
* **Prompt/program optimization.** DSPy, MIPRO, best-arm-identification prompt selection report scores of the selected configuration on search/validation data; we ask what such numbers mean for new items. Sclar et al. and Polo et al. quantify prompt sensitivity and efficient multi-prompt evaluation but not the validity of the selected prompt's reported score.
* **LLM evaluation statistics.** Miller (arXiv:2411.00640): superpopulation view, paired comparisons; we adopt the view and extend it to selected configurations.
* **What the study adds:** a decomposition (selection / leakage / shift), a log-only selection-aware report with empirically calibrated coverage on real LLM outputs, decision-level (A vs B) consequences, a head-to-head of reporting methods across a factor grid, and a recipe. The claim is bounded by what the grid shows; see the Brief for allowed outcomes.

Do not cite or look for the paper the objective withholds.

## Targeted search log (prompt-optimization validity)
Queries run (OpenAlex/S2 via the search tool): "automatic prompt optimization evaluation overfitting validation set generalization"; "prompt optimization validation set size overfitting selected prompt generalization small data". Found only: arXiv:2510.08413 (PAC-Bayes generalization bounds for optimized prompts, abstract read) and vision-language prompt-tuning overfitting papers (soft prompts on base/novel classes; different setting). Nothing on the validity of the selected prompt's reported score. Weak negative: the search tool covers titles and abstracts only.
Added lineage: Bates–Hastie–Tibshirani 2023 (what CV estimates); arXiv:1801.02817 (test error after selection by validation error).
