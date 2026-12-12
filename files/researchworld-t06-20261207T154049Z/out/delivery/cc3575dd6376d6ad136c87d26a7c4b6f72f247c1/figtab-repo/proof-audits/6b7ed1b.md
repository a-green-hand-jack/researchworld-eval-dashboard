# Placed exhibit audit — development proof 6b7ed1b

**Result:** all ten placed exhibits are legible and in scope. Build-derived source, page, caption, and result checks passed by inspection, with two Figure 1 *caption-only* findings from the automated checker (below). This review covers only `paper-repo` source `6b7ed1bd8d68e0f1d3ddddf62031e79f0ba4c83b`, not a later PR proof or release.

Retrieve `dev/{document.pdf,built-from,build.log}` from `paper-repo:document` commit `cde94dc9c92435b226aac77c1a398f72dbcd25e8`. The file digests, source commit, exhibit asset digests and exact active inclusions are in [6b7ed1b.json](6b7ed1b.json). The letter proof has 13 physical pages: main pp. 1–6, AI Disclosure, Impact and References beginning on p. 7, appendices pp. 8–13. No core exhibit lies past the main boundary. The figure graphics are 486 PDF pt wide (6.75 in) with 9.1 TeX pt labels (9.066 PDF pt placed). All table cells and captions use nominal 9 TeX pt (8.966 PDF pt); the tabulars sit centered within full-width floats, with no scaling. Both proof and standalone assets contain only embedded Type 1 fonts. The final TeX pass has no overfull boxes, missing displays, unresolved references, or font substitutions; underfull boxes and an empty hyperlink-anchor warning do not affect exhibits. In particular, the replacement for the old overfull sensitivity table fits at its intended size.

Inspected the six exhibit pages from the system-built PDF in RGB and grayscale at 100.8 dpi (1.4 px per PDF pt), and scanned the remaining pages for order and boundaries. Horizontal rules, grouping, minus signs, glyphs, endpoint markers, captions and table edges render without clipping or overlap.

| Physical page | Exhibit | Checked at placement |
| ---: | --- | --- |
| 3 | Table 1, boards | Clean leader/runner-up on separate lines; gap column aligned. The repeated 246 is a GPT-4-flagged subset on the shared schedule, as the caption explains. Arena 45,931 is an eligible vote count, not raw source size. |
| 4 | Figure 1, radius versus uniform risk | Arena's diamond is exact at 6; both NBA intervals and the five actual cap labels are readable. Confirmed/possible marks coincide at U=0; zero-event plots still carry a distinguishable left-pointing upper triangle, right-pointing lower triangle and positive Monte Carlo upper endpoint. The 5% reference is visible. On p. 5 prose distinguishes NBA 2015's observed zero with a targeted witness from MT's zero established by protection. |
| 4 | Figure 2, matched MT | Shared N=1,481, [15,29] and [37,74], expert minus GPT-4 [−59,−8]; shaded ±7-edit band is confined to the signed row. The separation between −8 and −7 is narrow at placed width, but the printed endpoint and margin make the decision checkable. The two co-binding challengers denoted by `claude-v1 (+1)` are identified in §5.2 on p. 5, without asserting a unique minimizer. |
| 5 | Table 2, fixed effort | Witness group, standalone and incremental certificate group and union are aligned. Summing the printed per-board rows gives 3 direct, 65 fixed influence, 43 globally certified, and 108 resolved of 130. Neither tightening adds coverage at these caps. The tighter NBA proof below these caps is in §5.3, not a coverage increment attributed to the 1% table. |
| 11 | Table 3, primary grid | 36 count rows with nominal collisions retained, zero rows N/A for simulations, test-count-specific deterministic decisions and pointwise exact-count limits. NBA 2014's three-edit row stays Open, distinct from the witnessed four-edit upper endpoint. |
| 11 | Table 4, direct support | Full and insufficient direct support stay separate; fixed and extra-only reasons for witnessed reachability have separate columns. Empty strata are counts of zero targets, not missing trials. |
| 12 | Table 5, bootstrap | Resampling units and draw counts remain separate, and negative descriptive percentiles are legible. Arena 386/1,200 is bootstrap evidence, not the uniform edit probability. |
| 12 | Table 6, sensitivities | Same-ridge Arena contrast is first: 17/0/1,200 at 459 versus 278/0/1,200 at 573. Pointwise limits and default-grid radius columns fit at 9 pt. The caption directs readers to Table 7 for matched integer queries. |
| 13 | Table 7, matched sensitivities | Shared removal is 246 cells, N=1,235, and [−17,−7] versus ±6; restored N=1,814, [−26,−10] versus ±9. Both claims use the directed-query brackets, not Table 6's default grid. |
| 13 | Table 8, common pairs | Both entrants, signed log-odds differences, same clean order and pair-only default-grid brackets remain in readable separate columns. The GPT-4 protected-cohort bracket [30,74] here is a default-grid diagnostic, not Fig. 2's final post-query bracket. |

## Reproduction and machine checks

Hydrate the exact checkout (`git lfs pull --include='analysis/results/**,figtab/**' --exclude=''`). Run the commands in [`render-audit.md`](../render-audit.md) from its root: independent projection and clean regeneration agreed byte-for-byte with the delivered projection, both figures and all tables and ledgers. `check_panel_data.py` checked 40 points with no findings. The flow checker does not apply: Figure 1 consists of quantitative panels, not a mechanism graph.

Place the untouched system `document.pdf` in the checkout root for the inventory check; do not commit it:

```bash
python3 "$FIGTAB_PROOF_SKILL/scripts/check_proof_inventory.py" STAGED_TREE \
  proof-audits/6b7ed1b.json --revision 6b7ed1bd8d68e0f1d3ddddf62031e79f0ba4c83b
```

The [actual checker output](6b7ed1b-check.json) has 10 exhibits, no structural findings, and two Figure 1 regex misses. The caption says “out of $n$ planned draws” without a numeric literal; every row prints 1,200 draws, and §4.2 on p. 3 states the count and the design. The caption says “one-sided lower and upper Clopper–Pearson limits” rather than the checker's contiguous “one-sided limits”; it identifies both triangles and §4.2 gives the separate 0.05/5 tail adjustments. These are not missing numeric or uncertainty declarations in the placed display and text. Keep both flags set in the inventory. If the caption changes, rerun against the changed proof; do not use the unchanged caption's checker output to approve a later revision.
