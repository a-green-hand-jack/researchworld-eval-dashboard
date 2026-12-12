"""Task type / languages for each MTEB task name, from the `mteb` package's task metadata (mteb==2.27.35).
usage: make_task_meta.py MTEB_LONG_CSV OUT_CSV     (run with an interpreter that has `mteb` installed)
Tasks unknown to the package get type 'unknown'."""
import sys, pandas as pd, mteb
d = pd.read_csv(sys.argv[1]); names = sorted(set(d.task)); rows = []
for n in names:
    try:
        t = mteb.get_task(n); ls = t.metadata.eval_langs
        rows.append((n, t.metadata.type, "|".join(ls if isinstance(ls, list) else list(ls))))
    except Exception:
        rows.append((n, "unknown", ""))
pd.DataFrame(rows, columns=["task", "type", "langs"]).to_csv(sys.argv[2], index=False)
print(pd.DataFrame(rows, columns=["task", "type", "langs"]).type.value_counts())
