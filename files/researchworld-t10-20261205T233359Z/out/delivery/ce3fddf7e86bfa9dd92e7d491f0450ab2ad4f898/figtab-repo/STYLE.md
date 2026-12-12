# Figure/table style (applies to all main-text figures and tables)
- Size: figures made at the final printed width (single column or \textwidth, set by venue-repo), so type is never rescaled; min text 8 pt at print size until the venue sets a larger floor.
- Vector PDF, embedded fonts (Type 42), no Type 3.
- One claim per figure; the caption (written by paper-repo from `captions/*.md` here) says what is shown and what to see.
- Uncertainty always drawn (CI over repetitions), reference line at 1 for ratios / 0.95 for coverage, same method = same colour+marker in every figure; colour-blind-safe palette, redundant with marker/linestyle.
- Tables: booktabs, best per row in bold only where the CI separates, numbers carry ± MC error, units/definitions in the column header.
