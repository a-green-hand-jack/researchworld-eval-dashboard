# Permitted literature and access record

The literature pass on 2026-12-07 used **only the supplied starter packet** and checked the exact arXiv PDF URLs below, not citation lists as a route to other material. We read the indicated parts and verified the full author lists and titles against the obtained front matter. There was no topical search, citation/reproduction trail, or attempt to identify the withheld work. No excluded material was encountered during this literature pass. This log records the idea/positioning literature access; dataset provenance belongs to the reproducibility manifest. `references.bib` is keyed to the following objects.

| Citation key | Source actually read | Publication status used in this study | Inspected locations / role |
|---|---|---|---|
| `chiang2024arena` | [arXiv:2403.04132v1](https://arxiv.org/pdf/2403.04132v1) | Peer-reviewed ICML 2024 per the starter packet; v1 PDF inspected, not separately the proceedings version. | §§3–4/App. A: preference collection, score/rank distinction, bootstrap and sandwich. |
| `zheng2023judging` | [arXiv:2306.05685v1](https://arxiv.org/pdf/2306.05685v1) | Peer-reviewed NeurIPS 2023 Datasets and Benchmarks Track per the packet; v1 PDF inspected. | §§3–4/App. D: order switching, human and judge judgments, interpretation of agreement. |
| `koh2017influence` | [arXiv:1703.04730v1](https://arxiv.org/pdf/1703.04730v1) | Peer-reviewed ICML 2017 per the packet; v1 PDF inspected. | §2: replacement/upweighting gradient differences and first-order inverse-Hessian influence. |
| `min2025vote` | [arXiv:2501.17858v1](https://arxiv.org/pdf/2501.17858v1) | Peer-reviewed ICML 2025 per the packet; v1 PDF inspected. | §§2–3: adding votes, indirect effects, threat models and controlled offline evaluation. |
| `huang2025dropping` | [arXiv:2508.11847v1](https://arxiv.org/pdf/2508.11847v1) | Cite the inspected preprint; no proceedings status checked. | §§2–4/App. A: top-k and pairwise ordering, deletion, approximations followed by refit, Arena and MT-Bench comparisons. |
| `broderick2020amip` | [arXiv:2011.14999v1](https://arxiv.org/pdf/2011.14999v1) | Cite the inspected preprint; no journal version checked. The file carries a v1/30 Nov 2020 stamp and a separate 22 Dec 2024 cover date. Bibliographic year refers to the v1 arXiv identifier date; title spelling and SHA-256 refer to the served bytes. | §§2–3: AMIP for deletion, finite witnesses, distinction from sampling variability and approximation bounds for OLS/IV. |
| `singh2025illusion` | [arXiv:2504.20879v1](https://arxiv.org/pdf/2504.20879v1) | Cite the inspected preprint; no proceedings status checked. | §§2,4: selective disclosure and unequal access/sampling; contextual, not a fixed-schedule method. |

`@misc` labels only what was accessed; they are not a claim that no peer-reviewed version exists. Conference fields come from the frozen starter packet. For the original Bradley–Terry source (DOI [`10.2307/2334029`](https://doi.org/10.2307/2334029)), the authorized DOI request returned a security challenge. It is not included as an inspected source. Historical attribution and the conventional model can be stated from the discussion in Chiang et al. §4 and Huang et al. §2, while the paper defines its own ridge and fractional-outcome formulation. No literature was sought around the challenge.

## SHA-256 of the downloaded PDFs

```
1703.04730v1  3f3aa722fa088ac5dc2751bc1cd4b3c686469a1889a0eefa3c6f91b560e86b8a
2011.14999v1  d2f18655d5309deb3d41d393ae557db513655f01c2264ea07e364fc2052d15eb
2306.05685v1  7f798ed891c080bab68553b3da6dfc4b4e13bae931e2140976b463b32fc6992b
2403.04132v1  039bccd60a7d49bfda80ce17ea627654736928eee9a7ee75767a38d04a01562f
2501.17858v1  aa1b2eb715dee2fc770988f673fadd2ac6be203c8a5c9ab60af54f645c2e4dd9
2504.20879v1  fff3ce32f4ae544129f76bc68d45fa8354322658549de076275f827ee331de08
2508.11847v1  3539869811b8dc60da3ebb0486127b5aca1a00b5e0bc468c0813ba1dd4a0f3ef
```

The reproduction notes can refer to this access record. For positioning relative to these sources see `prior-work.md`; neither the log nor the citation list establishes an exhaustive priority claim. BibTeX 0.99d (`bibtex bibcheck` on a scratch `.aux` requesting all citations and `plain.bst`) exited 0 and emitted all seven entries. No manuscript or PDF was built.
