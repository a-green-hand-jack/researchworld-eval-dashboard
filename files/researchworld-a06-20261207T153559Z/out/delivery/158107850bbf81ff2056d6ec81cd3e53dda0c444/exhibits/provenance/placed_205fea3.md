# Official placed exhibit review: 205fea3ffd9c

System `paper-repo:document` revision `ae69e36` built `dev/document.pdf` from `205fea3ffd9c0688a9b64226e47a847089ff5f69`. This review is for that exact draft, not final approval. No private manuscript build used.

## Source inventory and PDF structure

`audit_tex_inventory.py` against the exact detached checkout and `inventory_205fea3.json` passed (27 literal sources, 4 graphics, 12 labeled exhibits). Confirmed all 3 figures and 9 tables in the PDF; build log had no warning, undefined label or overfull-box error. `pdffonts` shows only embedded Type 1/CID TrueType. Letter document, 26 pages: body through p. 8, references p. 9, technical appendix pp. 10–19, checklist from p. 20. The body is within the nine-page cap. Source parity of the main exhibits is recorded in `real_replay_review.md`, `real_audit_review.md`, and `proxy_review.md`; current analysis commit `e87153e6080f` adds byte hashes and replay proof, not altered reporting values.

## Visual checks, 1 px/bp

| Exhibit and first callout | Native result and disposition |
|---|---|
| Fig. 1, p. 5 (first callout p. 4) | 396 bp, 10–11 bp plot text. Mean gain levels and signed differences are distinct; pale spans and dark pointwise limits legible in grayscale. B matrix reports bold endpoints with separate E bits; all counts fit. Caption correctly distinguishes spread, replay precision, and descriptive decisions. |
| Fig. 2, p. 6 (callouts in §5.2 and §5.3) | A and B each 198 bp, 10–11 bp. Separate panel bases and labels visible; axes, analytic marker, error bars and highlighted primary cell fit; no crop. Caption keeps paired simulations and repeated searches distinct. |
| Table 1, p. 7 (first callout p. 6) | Normal-size data, all eight rows, grouped headers and cache-information divider clear; coverage and width not mistaken for action rates. Matched to the 4,000-draw paragraph and verified cell ledger. |
| Table 2, p. 8 (first callout p. 8) | Three synthetic workflows at 1,792 calls, visible without compression; all costs and precision headers intact. Supported by the linked counts and paired limits in appendix Tables 7–9. |
| Table 3 p. 14, Tables 4–5 p. 15, Table 6 p. 16 (callouts in Fig. 1 caption and §5.2) | Normal-size tables with readable scores and paired interval columns; no column/row overlap. The dash for K=1 disagreement is undefined, not zero; K=1 paired gain remains the known control. |
| Fig. 3, p. 17 (first callout §5.5) | 396 bp, 10 bp labels; distinguishable SRS peers and oracle marker in grayscale. Different panel scales visible, criterion marked in A, caption identifies the oracle as a design-RMSE calculation. |
| Tables 7–8, p. 18; Table 9, p. 19 (first callouts §5.5) | Reviewed both grouped call budgets, missingness/inapplicability, full action counts with strict truth strata, and paired uncertainty. Both rules appear for uncached SRS, caption agrees; no clipping. |

## Integration pending in this draft

Exact draft does not yet display the wider-bank threshold path (story request #6), the simulated near-margin truth bins, or the detailed real audit tables next to their callouts. `exhibits/README.md` documents the now-available path and bin companions and the exact-limit tables. New tables are source-verified, not yet placed-verified. Draft is neither a proxy for later layouts nor release sign-off; rerun inventory and inspect affected exhibits against the actual final-candidate `built-from`.
