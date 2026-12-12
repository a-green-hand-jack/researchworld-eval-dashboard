# Official draft exhibit check: 24e16bf8e48a

The system's `document` branch revision `2c7ec74` delivered `dev/document.pdf`, `dev/build.log`, and `dev/built-from=24e16bf8e48ab3828bd0aa847a7a3910a0b8ce2a`. Reviewed that exact draft, not a locally built parallel PDF. The draft has the revised synthetic exhibits and benchmark prose, but precedes integration of the measured real replay/audit exhibits. It is not final-candidate approval.

## Structural

Ran `audit_tex_inventory.py` against the exact checkout and `exhibits/provenance/inventory_24e16bf.json`: 20 active TeX files, 2 graphics and 6 labels with first callouts. All confirmed in the compiled draft. 22 letter pages; body ends p. 7, references p. 8, technical appendix pp. 9–15 and checklist begins p. 16. `pdffonts`: no unembedded or Type 3 fonts. This scan applies to literal sources; source check does not substitute for reading pages.

## Placed review at 1 px/bp

- p. 5 Fig. 1: 198 bp native width, plot labels at least 10 bp, distinguishable analytical diamond and paired dots/intervals; correct caption/callout on p. 5. Body placement succeeds. This is the synthetic mechanism, not the still-unplaced real Figure 1.
- p. 6 Table 1 fixed-cap synthetic comparison: 396 bp, normal-size numeric columns and spanning headers; all three permitted m/cost rows visible and unambiguous, no overrun. Caption and first p. 6 callout specify the same 1,792 cap and census. No real claims attributed to this simulation.
- p. 13 Fig. 2 full-peer proxy: 396 bp native width, 10 bp minimum. Grayscale separates full-cache and scalar SRS symbols from the analytic headroom; the axis line and 0.5 pp reference are distinct; no clipping. Caption correctly spells out both SRS comparators and the finer scale in B. First callout on p. 6.
- p. 14 Tables 2–3 cost and action ledgers: full width and normal 10 bp type, cap group labels and inapplicable information/pricing cells readable. Caption now names both signed and component action rows. First callouts p. 6. Confirmed that the placed 256 vs 1,792 caps never merge into one comparison.
- p. 15 Table 4 paired intervals: full width, no clipping or overlapping columns at normal-size text; six rows visible, including both warm and cold at 1,792 and only on-hand at 256. Exact truth support and pointwise paired uncertainty match the source; first callout p. 6.

Showed all revised synthetic exhibits as intended in this draft. Need to reinspect after real results change pagination, labels, placement, captions and which tables are called out. Use the latest official build whose `built-from` matches the actual submission candidate.
