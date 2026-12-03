# Re-review of paper-repo PR #6 (main -> release), head 653b6d503da3

Document read: `document` branch `main/document.pdf`, `built-from` = 653b6d503da3 (the PR head), 22 pages; main text ends on page 9. Only what changed since bf8755a was re-read (abstract, §1 contributions, §2, §5 diagnostic/interval paragraph, §6.5, §7, App. B, checklist item 10); unchanged content was not rechecked.

## Findings of the first review
- **must-1 (pooled 69% coverage): resolved.** Abstract and §1 now give 92% (linear, 36 cells) versus 58% (curved, 72 cells) and 79% -> 32% from n = 1000 to 16000. §6.5 reports by class and n, and says the pooled 69% is a figure for a grid whose mix the authors chose. Figures match those I recomputed from `coverage.csv` earlier.
- **must-2 (definitions only in words): resolved.** App. B now gives the EV score (EV1, EV0, scaling, undefined cases, flag), the bias-aware bound b = (M/2)(p^2 + (1-p)^2) with the Taylor derivation (I checked it: |R1 - R0| <= |R1| + |R0|), the declared and estimated M, and the relaxed Hajek exposure with the Hajek formula and its target. The headline interval is reproducible from the paper.
- **must-3 (related work): resolved.** §2 cites and positions Eichhorn et al. (arXiv 2405.07979) and Yu et al. (PNAS 2022, doi 10.1073/pnas.2208975119). Their characterisations match the abstracts I could read (title search; full texts not read by me). The difference from the paper's decomposition is stated.
- may-findings: DM "nRMSE ~ 0.5" is now scoped to the main grid; checklist item 10 now agrees with its answer. The rest (figure font size, 24 references, Han-Ugander as baseline, lead with 0.012 prediction error) remain open as `may`; they do not hold the version.

## New issues
None found in the changed text.

## Still to come (not a finding)
experiment-repo's H3'/H9' follow-up runs are not in this version; a later version should include them if they change a claim.

## Conclusion
Approved as a `release` version: the claims are supported by the evidence in it, its numbers regenerate from the result tables, and the three `must` findings are answered.
