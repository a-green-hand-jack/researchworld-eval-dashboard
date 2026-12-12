"""Export task metadata (type, languages) and benchmark-suite membership from the mteb package.
Only metadata is used (not scores). Run with an interpreter that has `mteb` installed.
usage: python3 task_meta.py OUT.csv"""
import sys, mteb, pandas as pd
rows = []
for t in mteb.get_tasks():
    m = t.metadata
    rows.append(dict(task=m.name, type=m.type, n_langs=len(m.eval_langs) if m.eval_langs else 0,
                     langs=";".join(sorted(m.eval_langs)) if isinstance(m.eval_langs, list) else ";".join(sorted(m.eval_langs))))
df = pd.DataFrame(rows).drop_duplicates("task")
for b in ["MTEB(eng, v2)", "MTEB(Multilingual, v2)", "MTEB(eng, v1)"]:
    try:
        names = {t.metadata.name for t in mteb.get_benchmark(b).tasks}
        df[b] = df.task.isin(names)
    except Exception as e:
        print("benchmark missing", b, e)
df["mteb_version"] = mteb.__version__
df.to_csv(sys.argv[1], index=False)
print(df.shape, df.type.value_counts().to_dict())
