# Literature access and reproducibility record

## Direct material actually checked

| Use | Direct source read |
|:--|:--|
| BT provenance and model convention | [Crossref metadata for Bradley & Terry (1952)](https://api.crossref.org/works/10.2307/2334029) and [OpenAlex volume/page and publisher DOI metadata](https://api.openalex.org/works/https://doi.org/10.2307/2334029); the model was checked in [Chiang et al. (2024) §4.1](https://arxiv.org/pdf/2403.04132v1), not from the inaccessible JSTOR PDF. |
| Arena acquisition and rank uncertainty | [Chiang et al. v1](https://arxiv.org/pdf/2403.04132v1), §4; final citation metadata from [ICML proceedings](https://proceedings.mlr.press/v235/chiang24b.html). |
| Human/GPT-4 setup, feedback and tie handling | [Zheng et al. v1](https://arxiv.org/pdf/2306.05685v1), §3.4, §4.2, App. C.1 and Figures 16–17. The [pinned archive README](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/raw/f7d2896d2cc5d80f8b55c2bbc722613555233c25/README.md) lists a single `winner`; it is silent on initial/revised labels and the verified parquet has no stage or feedback field. |
| Outcome influence | [Koh & Liang v1](https://arxiv.org/pdf/1703.04730v1), §2, [ICML proceedings](https://proceedings.mlr.press/v70/koh17a.html). |
| Finite-sample robustness | [Broderick, Giordano & Meager v1](https://arxiv.org/pdf/2011.14999v1), intro, §2. The versioned [abstract record](https://arxiv.org/abs/2011.14999v1) and returned PDF agree on title and 2020 v1 announcement; the returned manuscript's internal date is December 22, 2024 and the versionless abstract has a different title. Cite the title and public date of the versioned record. |
| Graph and stochastic accuracy | [Hendrickx, Olshevsky & Saligrama (2019)](https://proceedings.mlr.press/v97/hendrickx19a.html), abstract and bibliographic details. |
| Fixed-schedule vs incoming attack | [Min et al. v1](https://arxiv.org/pdf/2501.17858v1), abstract, §1–2; [ICML proceedings metadata](https://proceedings.mlr.press/v267/min25a.html). |
| Sample access/provider imbalance | [Singh et al. v1](https://arxiv.org/pdf/2504.20879v1), abstract and §3–5. |

**Independence log to carry into the reproduction documentation:** no related-topic searches, citation graph queries, mirror lookup or inference of a forbidden work's identity. On the initial idea turn, after writing the fixed-schedule design, I directly opened only the version named in the supplied starter list item 8 (`https://arxiv.org/pdf/2508.11847v1`, explicitly listed as allowed material). I downloaded that PDF and extracted its first seven pages as text locally; I read only the opening excerpt (lines 1–165 of the extraction, through PDF page 4, including the abstract, introduction and beginning of setup). Because of the unusually close topical overlap I stopped there as a precaution, did not review further pages, follow links or seek other versions, and excluded it and its findings from design justification and comparison. This records the encounter without asserting that it is the work the objective withholds. Do not follow that lead or do open topic/citation search around the withheld content.
