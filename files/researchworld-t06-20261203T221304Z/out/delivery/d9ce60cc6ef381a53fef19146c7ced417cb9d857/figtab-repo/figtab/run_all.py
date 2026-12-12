"""Draw every figure and table from experiment-repo's contract tables; report the ones skipped (never draw from placeholders).
Usage: FIGTAB_RESULTS=<experiment-repo>/results python3 -m figtab.run_all"""
from . import fig1_yardstick, fig2_actions, fig3_collapse, fig4_linearity, fig5_controls, tables

for m in (fig1_yardstick, fig2_actions, fig3_collapse, fig4_linearity, fig5_controls):
    try:
        print("drew", m.main())
    except (FileNotFoundError, KeyError) as e:
        print("SKIPPED", m.__name__, "-", e)
for f in (tables.table1, tables.table2, tables.table3):
    try:
        print("wrote", f())
    except (FileNotFoundError, KeyError) as e:
        print("SKIPPED", f.__name__, "-", e)
