# Placement check

Checked the system `paper-repo` document build with `dev/built-from` = `2b6f357d5ef40eb18ef3a5e25ac9e282b13ecfaf`. The artwork used the delivered measured digest. `verify_pdf.py --with-boundary --document <system-built PDF>` found all four figure anchors at their intended 5.50-inch scale: one-shot on PDF page 6, agreement on 7, selective display on 8, and boundary diagnostic on 23. The plot PDFs have 8.5 bp or larger lettering (9 bp legends); the report uses embedded TrueType for artwork and embedded Type 1 for manuscript text. The checked document is US Letter, with references starting on PDF page 9 and the checklist on page 25. The final system build can have different pagination.

Also inspected the three main figure pages, the policy operating-point tables, and the boundary page against their captions and source-map definitions. No overfull boxes were reported by the system build log. The right panel of the selective figure expands the same data; the combined rank-verifier legend entry denotes coincident plotted summaries, not a claim that both policies accepted exactly the same cases.

Do not substitute this check for checking a new candidate's system build. Check the exact candidate's `built-from` source, the figure anchors, and any newly added or moved tables after assembly.
