# Bibliography provenance

`references.bib` contains only sources inspected in the supplied `starter_literature.md`. We fetched the exact arXiv PDFs listed below and used `pdftotext -layout` to inspect the relevant sections. The manuscript may cite a conference publication when applicable; this table identifies the exact copy consulted. Each version is accessible as `https://arxiv.org/pdf/<version>`.

| Cite key | arXiv version | Relevant passage |
|---|---|---|
| `power2022grokking` | `2201.02177v1` | §3 and App. A: delayed validation, finite algorithmic data, splits and optimizer comparisons |
| `davies2023unifying` | `2303.06173v1` | §3.1, Figs. 4–6 and App. B: Transformer width and time on modular division, including temporal grokking across widths |
| `nanda2023progress` | `2301.05217v3` | Introduction and App. A: Fourier circuit, restricted/excluded loss, and transformer specification |
| `liu2023omnigrok` | `2210.01117v2` | §3, §5.1 and Fig. 7: norm landscapes and norm-constrained modular-addition training |
| `varma2023efficiency` | `2309.02390v1` | §1 and App. A: circuit efficiency, data-size dependence, and nonmonotonic trajectories |
| `kumar2024transition` | `2310.06110v3` | §4.1, §5, §6 Fig. 6(b), App. §8.3: lazy/rich dynamics, output scaling with AdamW on modular addition, and a GD perceptron |
| `zhang2017rethinking` | `1611.03530v2` | §1.1: data randomization as a control for fitting capacity |
| `nakkiran2020deep` | `1912.02292v1` | §1 and Figs. 1–2: model-wise versus epoch-wise double descent |
| `loshchilov2019decoupled` | `1711.05101v3` | §2: decoupled shrink and adaptive update |

**Quarantine.** Bibliography work used only direct retrieval of these supplied source IDs. No thematic search, citation graph, or outbound related-work links were used to locate other sources. No reserved work or discussion was identified or knowingly accessed. The manuscript's novelty comparison is against the inspected, permitted literature; it does not claim priority for varying either width or output scale on modular arithmetic. Davies et al. sweep width and time; Kumar et al. vary output scale. This study tests a matched change to the adaptive readout update (at fixed initialized logits and decay within width) and decomposes the resulting finite-horizon timing contrasts.
