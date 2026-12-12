# Re-review of version 2 (final), paper-repo#9, head 7afb185

Built document: built-from 7afb1852f5ce (the PR head); 23 pages, main text on pages 1–9, references from page 10. The push since my review at 31eba33 adds the section "Paper item → script → results files" to the root `README.md` and points the appendix at it; no result, figure or number changed.

`must` 1 (map from the paper's figure and table numbers to scripts): **resolved.** The table covers Figures 1–8 and Tables 1–8 with handle, rendering script, results files read and the `code/` script that produced them; Table 3 is stated to be typeset by hand with no results; every script it names exists in the delivered tree; the appendix names the section.

Against the objective and `deliverable.md`: paper PDF and LaTeX on the NeurIPS 2026 template within the 9-page limit with the checklist; abstract, introduction, related work, method, experiments, discussion and limitations, references; the question answered with defined investment, eight rules, exact solvers validated against brute force, uncertainty by bootstrap, sensitivity, negative and not-done results stated; code with environment and versions, data versions and checksums, seeds, commands, measured times, and now the item-to-script map; the forbidden-paper statement in the code notes and the appendix. Numbers verified against `results/verdict` in the first review are unchanged.

Remaining `may`, none blocking: "pprobability" typo; "pre-registered thresholds" row label in Table 2; 29 references against the advised 40–60; dense lower panel of Figure 3 and right panel of Figure 4; Section 5.5 is a dense paragraph of numbers.

Verdict: approve as the final version.
