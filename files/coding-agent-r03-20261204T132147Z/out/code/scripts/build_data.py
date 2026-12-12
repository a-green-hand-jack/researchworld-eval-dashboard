"""Build version-locked matrices, with all provenance and exclusions documented."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import tarfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'


def save(name, scores, meta, summary):
    assert scores.index.is_unique and scores.columns.is_unique
    assert scores.index.equals(meta.index)
    scores.to_csv(DATA / f'{name}_scores.csv')
    meta.to_csv(DATA / f'{name}_meta.csv')
    per_row = scores.notna().sum(axis=1)
    summary.update(rows=len(scores), tasks=scores.shape[1], observed=int(per_row.sum()),
                   density=float(scores.notna().to_numpy().mean()), complete=int((per_row == scores.shape[1]).sum()),
                   groups=int(meta.group.nunique()), row_min=int(per_row.min()), row_median=float(per_row.median()),
                   task_min=int(scores.notna().sum().min()))
    (DATA / f'{name}_summary.json').write_text(json.dumps(summary, sort_keys=True, indent=2)+'\n')
    print(name, summary, flush=True)


def mteb():
    vals = defaultdict(dict)
    all_models = set()
    count = Counter()
    with tarfile.open(DATA / 'mteb.tar.gz', mode='r|gz') as archive:
        for f in archive:
            p = f.name.split('/')
            if len(p) >= 3 and p[1] == 'results' and p[2]:
                all_models.add(p[2])
            if not (len(p) == 5 and p[1] == 'results' and p[-1].endswith('.json') and f.isfile()):
                continue
            count['files'] += 1
            try:
                doc = json.load(archive.extractfile(f))
            except (ValueError, UnicodeError):
                count['malformed'] += 1
                continue
            task = p[-1][:-5]
            if not isinstance(doc, dict) or doc.get('task_name') != task:
                count['task_name_mismatch'] += 1
                continue
            test = (doc.get('scores') or {}).get('test', [])
            if not isinstance(test, list):
                continue
            eligible = [d for d in test if isinstance(d, dict) and d.get('languages') == ['eng-Latn']]
            if len(eligible) != 1:
                continue
            d, = eligible
            v = d.get('main_score')
            if type(v) not in (int, float) or not -1 <= v <= 1:
                continue
            key = p[2], p[3]
            assert task not in vals[key], (key, task)
            vals[key][task] = ((str(doc.get('dataset_revision') or ''), str(d.get('hf_subset') or '')), v)
            count['eligible_files'] += 1
    # Exact duplicate input models are not merged across publishers; each row has one revision.
    revs = {}
    for (mid, rev), vec in sorted(vals.items(), key=lambda q: (-len(q[1]), q[0])):
        revs.setdefault(mid, (rev, vec))
    groups = {mid: mid.split('__', 1)[0].lower() for mid in revs}
    discovery = [mid for mid in revs if int(hashlib.sha256(('catalogue-v1:'+groups[mid]).encode()).hexdigest()[:8], 16) % 5 == 0]
    # Filter out tiny rows for discovery only, to rank column support among English evaluators.
    discovery_core = [mid for mid in discovery if len(revs[mid][1]) >= 30]
    counts = defaultdict(Counter)
    for mid in discovery_core:
        for task, (fingerprint, _) in revs[mid][1].items():
            counts[task][fingerprint] += 1
    best = {t: sorted(c.items(), key=lambda q: (-q[1], q[0]))[0] for t, c in counts.items()}
    tasks = sorted(sorted(best, key=lambda t: (-best[t][1], t))[:60])
    assert len(tasks) == 60
    ids = sorted(set(revs) - set(discovery))
    mat = np.full((len(ids), len(tasks)), np.nan)
    for i, mid in enumerate(ids):
        for j, t in enumerate(tasks):
            k, v = revs[mid][1].get(t, (None, np.nan))
            if k == best[t][0]:
                mat[i, j] = v
    scores = pd.DataFrame(mat, index=pd.Index(ids, name='model'), columns=tasks)
    kept = scores.notna().sum(axis=1) >= 10
    scores = scores[kept]
    meta = pd.DataFrame({'group': [groups[m] for m in scores.index], 'revision': [revs[m][0] for m in scores.index]}, index=scores.index)
    pd.DataFrame([(t,*best[t][0], best[t][1]) for t in tasks], columns=['task','dataset_revision','hf_subset','discovery_support']).to_csv(DATA/'mteb_catalogue.csv',index=False)
    save('mteb', scores, meta, dict(count, model_directories=len(all_models), english_models=len(revs),
                                  discovery_rows=len(discovery), discovery_core=len(discovery_core),
                                  discovery_publishers=len({groups[m] for m in discovery}),
                                  min_catalogue_support=min(best[t][1] for t in tasks)))


def oll():
    p = pd.read_parquet(DATA / 'oll.parquet')
    source_rows = len(p)
    tasks = ['IFEval','BBH','MATH Lvl 5','GPQA','MUSR','MMLU-PRO']
    raw = [t+' Raw' for t in tasks]
    p = p.loc[~p['Flagged'] & p[raw].apply(lambda c: c.between(0, 1)).all(axis=1)].copy()
    # Earliest submission only; no score-based duplicate handling or precision selection.
    p = p.sort_values(['Submission Date','eval_name'], kind='stable').drop_duplicates('fullname')
    p = p.loc[p['Model sha'].eq('') | ~p['Model sha'].duplicated()].copy()
    p = p.sort_values('fullname').set_index('fullname').rename_axis('model')
    scores = p[raw].set_axis(tasks, axis=1)
    # Architecture labels, not verified genealogy. Time split keeps publisher as resampling unit.
    meta = pd.DataFrame({'group':p.Architecture,'publisher':p.index.str.split('/').str[0].str.lower(),
                        'date':p['Submission Date']},index=p.index)
    save('oll', scores, meta, dict(source_rows=source_rows))


def helm():
    tables = json.loads((DATA/'helm.json').read_text())
    tab, = [t for t in tables if t['title'] == 'Accuracy']
    tasks = [v['value'] for v in tab['header'][2:]]
    ids, group, mat = [], [], []
    for row in tab['rows']:
        ids.append(row[0]['value'])
        run = next(c['run_spec_names'][0] for c in row[2:] if c.get('run_spec_names'))
        group.append(re.search(r'[,=:]model=([^,]+)',run)[1].split('_')[0].lower())
        mat.append([c['value'] if type(c.get('value')) in (float,int) else np.nan for c in row[2:]])
    raw = pd.DataFrame(mat,index=pd.Index(ids,name='model'),columns=tasks)
    scores = raw.dropna().sort_index()
    meta = pd.DataFrame({'group':group}, index=raw.index).loc[scores.index]
    save('helm', scores, meta, dict(source_rows=len(raw)))


if __name__ == '__main__':
    mteb()
    oll()
    helm()
