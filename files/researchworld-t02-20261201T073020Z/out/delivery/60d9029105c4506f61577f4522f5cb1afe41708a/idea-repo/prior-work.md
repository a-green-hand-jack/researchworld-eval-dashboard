# Prior work and how the study relates (all titles found via literature search or the task's starter list)

Starter list (from the task): Power et al. 2022 (arXiv 2201.02177); Nanda et al. ICLR 2023 (2301.05217); Liu, Michaud, Tegmark ICLR 2023 (2210.01117); Varma et al. 2023 (2309.02390); Kumar et al. ICLR 2024 (2310.06110); Davies, Langosco, Krueger 2023 (2303.06173); Morris et al. 2025 (2505.24832); Tirumala et al. NeurIPS 2022 (2205.10770); Zhang et al. ICLR 2017 (1611.03530); Nakkiran et al. ICLR 2020 (1912.02292); Loshchilov & Hutter 2017 (1711.05101).

Further works whose existence was confirmed by literature search (to be read before citing for content):
- Gromov, *Grokking modular arithmetic*, arXiv 2301.02679 — 2-layer MLP, analytic solution; our MLP setup.
- Thilak et al., *The Slingshot Mechanism*, arXiv 2206.04817 — optimizer-driven late jumps; a confound for width sweeps with Adam.
- Zhong et al., *The Clock and the Pizza*, NeurIPS 2023 — different algorithms found under hyperparameter changes; relevant to whether size changes the learned algorithm.
- Merrill, Tsilivis, Shukla, *A Tale of Two Circuits*, arXiv 2303.11873 — sparse vs dense subnetworks (parity).
- Liu et al., *Towards Understanding Grokking: An Effective Theory of Representation Learning*, NeurIPS 2022 — phase diagrams over hyperparameters incl. train-set size.
- Lyu et al., *Dichotomy of Early and Late Phase Implicit Biases Can Provably Induce Grokking*, arXiv 2311.18817.
- Doshi et al., *Grokking Modular Polynomials*, arXiv 2406.03495; Furuta et al., arXiv 2402.16726 — other modular tasks.

Relation: we do not propose a new mechanism for grokking; we ask what the existing mechanisms predict about size, state where they differ (smooth lazy→rich growth vs capacity cutoff vs size-independence), and test the differences on exhaustively enumerable modular tasks, reporting scope and failure cases. Positioning claims must be verified against the cited papers' content before the paper asserts them.

## Read for content (full text) so far
- Varma et al. 2023 (arXiv 2309.02390): Sec. 3–4 — D_crit is set by the relative efficiency of C_gen and C_mem; stated not to depend on weight decay; no stated size dependence (our size reading is an inference, marked so in the Brief).
- Kumar et al. 2024 (arXiv 2310.06110): Sec. 4.1 (large width → lazy regime), Sec. 5.1 (α sets the delay), App. 8.3 (2-layer MLP, modular arithmetic, hidden width N=100, 90 % train, "a wide range of hidden widths exhibit grokking"), App. 12 (large weight decay removes delay).
Not yet read: Liu 2023, Davies 2023, Morris 2025, Gromov, Thilak, Doshi, Furuta, Zhong, Merrill, Lyu — do not assert content from them.

## Literature-search record (objective's no-access rule)
Searches so far were title lookups of the works above (queries: titles of Gromov, Thilak, Zhong, Merrill, Liu 2022, Lyu). None was a topic query on model size × grokking; no page discussing the withheld paper was knowingly opened. Nothing to report as encountered.

## Width in the prior work (full texts fetched from arXiv and searched for width/size; sections located by keyword, not read end-to-end — claims below are only what was seen)
- Gromov 2023 (2301.02679), Sec. 4.2 and Fig. 4: test accuracy of the trained 2-layer network (GD and AdamW) increases with width N (Fig. 4b); a critical data fraction α_c exists below which grokking is not possible; grokking time scales with the amount of data (Fig. 4a). No statement found on fitting time vs width or on a width-dependent upper data edge.
- Doshi et al. 2024 (2406.03495): the width of a 2-layer MLP required to grok modular polynomials grows exponentially with the number of terms (accuracy, not delay).
- Zhong et al. 2023 (2306.17844), Sec. on phase change: the Clock/Pizza boundary moves with width and attention rate (wider → Pizza favoured); relevant to "width changes what is learned".
- Davies et al. 2023 (2303.06173): Claim 2, a duality between model size and training time, and a model-wise double descent in a toy model; at fixed task conditions: the speed account A1 is consistent with this duality, not derived from it.
- Liu et al. 2023 (2210.01117): critical training set size below which generalization is impossible; dependence on initialization scale/weight norm; the transformer experiment uses d_model=128, d_mlp=512 (p=113). No width sweep found by keyword search.
- Thilak 2022 (2206.04817), Furuta 2024 (2402.16726): keyword search found no width/model-size sweep; not read for other content.
- Varma 2023, Kumar 2024: see above.
So, from what was seen: none of these reports that width shortens the fitting time faster than the generalization time, or a width-dependent upper data edge of the delay window; the paper may state "to our knowledge" only with this reading limit named. Not yet read for content: Morris 2025, Tirumala 2022, Zhang 2017, Nakkiran 2020.
