"""Parse HELM MMLU v1.13.0 per-subject JSON tables into one models x subjects matrix.
Usage: python -I build_helm.py <raw_dir_files> <out_dir>
"""
import json, glob, os, re, sys, hashlib
import pandas as pd

raw, out = sys.argv[1], sys.argv[2]
pat = re.compile(r"^mmlu_(.+)_mmlu_\1_subject:\1\.json$")
rows, ncount = {}, {}
subjects = []
for f in sorted(glob.glob(os.path.join(raw, "groups/json/*.json"))):
    m = pat.match(os.path.basename(f))
    if not m:
        continue
    subj = m.group(1)
    d = json.load(open(f))
    hdr = [h['value'] for h in d['header']]
    iem, ieval = hdr.index('EM'), hdr.index('# eval')
    subjects.append(subj)
    for r in d['rows']:
        name = r[0]['value']
        em = r[iem].get('value') if isinstance(r[iem], dict) else None
        ne = r[ieval].get('value') if isinstance(r[ieval], dict) else None
        rows.setdefault(name, {})[subj] = em
        ncount.setdefault(name, {})[subj] = ne
df = pd.DataFrame(rows).T[subjects] * 100.0
nev = pd.DataFrame(ncount).T[subjects]
print("subjects", len(subjects), "models", len(df), "missing cells", int(df.isna().sum().sum()))
print(df.isna().sum()[df.isna().sum() > 0])
print("n_eval range", float(nev.min().min()), float(nev.max().max()))
os.makedirs(out, exist_ok=True)
df.to_csv(os.path.join(out, "helm_mmlu_v1.13.0_scores.csv"), index_label="model")
nev.to_csv(os.path.join(out, "helm_mmlu_v1.13.0_neval.csv"), index_label="model")
for fn in ["helm_mmlu_v1.13.0_scores.csv"]:
    print(fn, hashlib.sha256(open(os.path.join(out, fn), 'rb').read()).hexdigest())
