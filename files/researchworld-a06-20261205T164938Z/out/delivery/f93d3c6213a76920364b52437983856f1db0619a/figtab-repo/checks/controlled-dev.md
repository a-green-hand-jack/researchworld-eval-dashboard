# Controlled appendix placement QA — interim system build

Inspected `paper-repo:document` `dev/document.pdf` at `built-from` `b1c4ad83d810b942c880211c79842edb868fea98`. Simulation and exact planning results only, no real-panel evidence in this build.

| Display | PDF page | Placed check |
|---|---:|---|
| Exact planning figure; design budget table | 5; 8 | 396.01 PDF bp wide with minimum lettering of 10.00 bp; table/caption fit |
| Controlled 25% incumbent figure and boundary table | 9 | 396.01 PDF bp wide with minimum lettering of 10.00 bp; all 16 rows and exact denominators visible |
| Controlled 50% incumbent figure, boundary and exact check tables | 10 | Same figure width and minimum lettering; two attached table captions above floats, all rows visible |
| Controlled trade-off and paired ablation tables | 11 | Three readable floats, including signed differences and bracketed MC limits, with no clipping or line overflow |

Table caption anchors 9.86–10.06 PDF bp. No Type 3 fonts or overfull box warnings. Inspected the controlled pages at 100 DPI; axis ticks, line/marker keys and signs remain visible. The near-overlapping stratified and poststratified curves indicate similar measured rates at this scale; the tables preserve their differences. Cross-checked the 50%-incumbent weak-strata small-budget direct false-certification entry `335/20,000`, the largest absolute preallocation residual `+0.723 pp`, and the same-construction 50%/weak-strata large-budget contrast `−0.990 pp [−1.333, −0.647]` against run-backed inputs. Boundary captions should specify a shared **decision rule**, not imply that methods use identical interval constructions. Recheck once real and factorial results are integrated.
