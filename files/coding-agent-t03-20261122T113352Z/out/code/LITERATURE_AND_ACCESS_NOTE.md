# Literature search and access note

Task rule: do not search for / read the published paper that studied this question, nor pages citing or discussing it.

Searches actually made (via the provided literature search tool; only titles/abstract snippets were returned):
`Improving KernelSHAP...`, `Sampling Permutations for Shapley Value Estimation`, `Reliable Post hoc Explanations: Modeling Uncertainty in
Explainability`, `Explaining prediction models and individual predictions with feature contributions` (Strumbelj & Kononenko; returned
the 2010 JMLR paper), `On the Robustness of Interpretability Methods`, `An efficient explanation of individual classifications using
game theory`, `Statistical stability indices for LIME`, `Provably Accurate Shapley Value Estimation via Leverage Score Sampling`; one query for
the Rashomon effect/explanation multiplicity failed (HTTP 502) and was not repeated. I deliberately used title queries for known papers
and did not query for the study's own question (e.g. "reliability of a single SHAP run").
Pages fetched: arXiv abstract pages of Yuan et al. (2204.11351) and Krishna et al. (2202.01602) (both on the starter list) to verify author lists;
GitHub repository `rtealwitter/leverageshap` (code of the starter-list paper by Musco & Witter; MIT licence), cloned for its sampler.
Snippets of other papers appeared in result lists (e.g. "Improving the Weighting Strategy in KernelSHAP", "A Unified Framework for Provably
Efficient Algorithms to Estimate Shapley Values", "Revisiting the robustness of post-hoc interpretability methods", GLIME); none of them is, to my
knowledge, the withheld paper, and only GLIME (a LIME-stability paper) is cited, from its title/abstract snippet. Nothing resembling the
withheld paper was encountered or read.
Also fetched (not literature): NeurIPS 2026 call-for-papers page and style-file archive; folktables/UCI/OpenML data files.
