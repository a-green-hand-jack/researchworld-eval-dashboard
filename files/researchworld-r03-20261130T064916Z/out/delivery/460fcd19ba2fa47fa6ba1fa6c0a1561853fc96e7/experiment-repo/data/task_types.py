"""Task-name -> (type, category, domains, eval_langs) from the TaskMetadata blocks in the mteb source
(pip download mteb==2.27.27 --no-deps; unzip). Regex, no import of mteb.
usage: python3 data/task_types.py <unzipped mteb dir> <out csv>"""
import re, glob, sys, os, pandas as pd
root, out = sys.argv[1], sys.argv[2]
rows = []
for f in glob.glob(os.path.join(root, "mteb/tasks/**/*.py"), recursive=True):
    s = open(f).read()
    folder = os.path.relpath(f, os.path.join(root, "mteb/tasks")).split(os.sep)[0]
    for m in re.finditer(r'TaskMetadata\(\s*name="([^"]+)"', s):
        blk = s[m.end(): m.end() + 3000]
        g = lambda k: (re.search(k + r'\s*=\s*"([^"]*)"', blk) or [None, None])[1]
        dom = re.search(r'domains\s*=\s*\[([^\]]*)\]', blk)
        rows.append(dict(task=m.group(1), folder=folder, type=g("type"), category=g("category"),
                         main_score=g("main_score"), domains="|".join(re.findall(r'"([^"]+)"', dom.group(1))) if dom else ""))
df = pd.DataFrame(rows).drop_duplicates("task")
df.to_csv(out, index=False)
print(df.shape); print(df.type.value_counts())
