# What accepted ICML papers put in the main text

**Sample and scope.** Three accepted ICML proceedings papers, accessed 2026-12-07 directly via their named PMLR records and proceedings PDFs. Chiang et al. and Koh & Liang are supplied starter works; Ioffe & Szegedy is a preselected, unrelated historical comparator. No proceedings-index or topic search, citation chaining, or use of material reserved by the objective. This is a small purposive sample, not an ICML-wide distribution or a 2027 accepted-paper sample (none exists yet). The proceedings editions are typesetting/writing examples, not authorities for the current rules.

| Accepted paper and PDF | Abstract sentences | Body pages touched | Numbered main figures | Numbered main tables | Bibliography entries | Appendix in this PDF |
|---|---:|---:|---:|---:|---:|---|
| Chiang et al., **Chatbot Arena** (ICML 2024), [PMLR 235:8359–8388][arena] · [PDF][arena-pdf] | 9 | 9 | 7 (1–7) | 5 (1–5) | 52 | PDF pp. 13–30 (18), starting with post-reference figures before §A |
| Koh & Liang, **Understanding Black-box Predictions via Influence Functions** (ICML 2017), [PMLR 70:1885–1894][koh] · [PDF][koh-pdf] | 5 | 8 | 6 (1–6) | 0 | 48 | None; proceedings record links a separate historical supplement |
| Ioffe & Szegedy, **Batch Normalization** (ICML 2015), [PMLR 37:448–456][bn] · [PDF][bn-pdf] | 7 | 8 | 4 (1–4) | 0 | 24 | None; proceedings record links a separate historical supplement |

**How counted.** Use one-based PDF page indices, not the PMLR volume page numbers. Body runs from PDF p. 1 through the last conclusion/body paragraph, excluding acknowledgments, impact, references and post-reference appendices even when they share the final body page. Count figures/tables by numbered caption, each multi-panel caption once, ignoring caption mentions, equations and pseudocode (Ioffe & Szegedy include two separately numbered algorithms). Bibliography counts are entries, not in-text mentions or inferred unique works in the literature. Count first lines of hanging-indented entries in each References column (locators below), checking text and author starts; continuation lines and the References heading do not count. All three abstracts are one paragraph; count sentence-ending punctuation excluding abbreviations, URLs and decimal points.

- Chiang et al. References per PDF page (left/right, where present): p. 9 `0/9`, p. 10 `13/9`, p. 11 `10/9`, p. 12 `2/0`. PDF SHA-256 `16015261ba4befe8dfd6f495bcba4fc811d5f2c88d918822a099e23a84518854`.
- Koh & Liang: p. 9 `9/14`, p. 10 `14/11`. PDF SHA-256 `715fb9f935b0af32c7ae1f0d834fd5158edb279a575a4ae91196d1830f281f65`.
- Ioffe & Szegedy: p. 9 `13/11`. PDF SHA-256 `f2eb20b4e97409aef516a6506ea76c7c051860eeded3006a6d9687c364847b27`.

## How the abstract and introduction work

- **Chatbot Arena** (abstract p. 1; introduction pp. 1–2): the abstract goes from alignment evaluation as a practical problem to an open platform, the pairwise crowdsourcing design, scale, and what the diversity and expert-agreement analyses show. The introduction uses a first-page taxonomy figure to position the work on question source and outcome metric, explains why static ground-truth tests leave an evaluation gap, then walks from collection to ranking and validation. It closes with an explicit contribution list (platform, analysis, data and active comparison sampling) before a separate related-work section. The presentation makes the evaluation design and its validation as conspicuous as the estimator.
- **Influence Functions** (abstract and introduction p. 1): the abstract opens with a concrete explanatory question, introduces an established statistical tool, states the practical computational interface, qualifies the scope of the approximation and names evaluated uses. The introduction distinguishes explanations in terms of a fixed model from explanations through training data. It motivates a counterfactual against the direct cost of retraining; then it positions the classical tool, relevant prior work, computational and assumption barriers, and what the experiments test. No separate intro contribution list is needed to state a contrast clearly.
- **Batch Normalization** (abstract p. 1; introduction pp. 1–2): the abstract names the optimization problem, gives the mechanism and ends with quantitative comparative evidence. The introduction connects the training procedure to the diagnosed difficulty, explains the proposed change in plain terms and previews results relative to a strong comparison before the technical method. This is an example of using a measured conclusion rather than a promise as the abstract’s payoff.

## Planning advice, not venue rules

- Follow the **current** 4–6 sentence abstract norm even where historical work runs longer: problem and fixed-schedule question → estimate/certificate/witness (as actually delivered) → studied designs → decisive result and applicable scope. No unmeasured numeric claims. An unresolved result should identify what the evidence excludes and what it leaves open.
- The introduction should distinguish changes to recorded outcomes from changes to the schedule or the sampling process, explain the practical decision and nearest alternatives, and state method, evaluation and result as separate contributions. Keep both headline conditions intelligible without the appendix.
- The sample spans 4–7 numbered figures and 0–5 tables; the proposed two substantive figures plus two tables is a reasonable **budget**, not a quota. The historical 9-page body is not permission to exceed the current 8-page review limit. The appendix’s length is governed by readability and needed evidence, not the single observed 18-page example.
- The observed 24–52 bibliography entries are descriptive, not targets. Cite the inspected nearest work, data and methodology needed to establish context and reproduce the study; do not pad or broaden discovery into reserved material. These sample papers are not a requirement to cite all three in the manuscript.

[arena]: https://proceedings.mlr.press/v235/chiang24b.html
[arena-pdf]: https://raw.githubusercontent.com/mlresearch/v235/main/assets/chiang24b/chiang24b.pdf
[koh]: https://proceedings.mlr.press/v70/koh17a.html
[koh-pdf]: https://proceedings.mlr.press/v70/koh17a/koh17a.pdf
[bn]: https://proceedings.mlr.press/v37/ioffe15.html
[bn-pdf]: https://proceedings.mlr.press/v37/ioffe15.pdf
