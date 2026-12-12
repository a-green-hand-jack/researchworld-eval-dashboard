"""Optional auditable retrieval of public card fields; no model weights or scores."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

import pandas as pd


def candidate_versions(prepared):
    e = pd.read_parquet(prepared/'mteb_endpoints.parquet')
    roster = pd.read_csv(prepared/'mteb_tasks.csv').query('superseded_by.isna()').task
    meta = pd.read_csv(prepared/'mteb_registry_models.csv').drop_duplicates('model').set_index('model')
    e = e[e.task.isin(roster) & e.status.eq('ok')]
    count = (e.groupby(['model', 'model_revision']).size().rename('available').reset_index())
    count['registry_match'] = count.model.map(meta.revision) == count.model_revision
    best = (count.sort_values(['model', 'available', 'registry_match', 'model_revision'],
                             ascending=[True, False, False, True]).drop_duplicates('model'))
    return best.sort_values('model'), meta


def fetch(item):
    model, revision, regime = item
    base = 'https://huggingface.co/api/models/' + quote(model, safe='/')
    url = base + ('/revision/'+quote(revision, safe='') if revision else '')
    url += '?' + urlencode([('expand[]','cardData'), ('expand[]','sha'), ('expand[]','tags')])
    rec = dict(model=model, requested_revision=revision, source_url=url, regime=regime)
    for attempt in range(3):
        try:
            with urlopen(url, timeout=8) as handle:
                d = json.load(handle)
            card = d.get('cardData') or {}
            bases = card.get('base_model', [])
            if not bases:
                bases = [x.split(':',2)[-1] for x in (d.get('tags') or []) if x.startswith('base_model:')]
            if isinstance(bases, str):
                bases = [bases]
            if not isinstance(bases, list):
                bases = []
            rec.update(status='ok', returned_id=d.get('id'), returned_sha=d.get('sha'),
                       base_models=sorted({x.strip() for x in bases if isinstance(x,str) and '/' in x}),
                       base_model_relation=card.get('base_model_relation'))
            break
        except HTTPError as e:
            rec.update(status=f'http_{e.code}')
            if e.code not in {429, 500, 502, 503, 504}:
                break
        except (URLError, TimeoutError, ValueError) as e:
            rec.update(status=type(e).__name__)
        if attempt < 2:
            time.sleep(0.7*(attempt+1))
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--parents', action='store_true', help='follow reported roots, with default-branch provenance')
    args = p.parse_args()
    models, meta = candidate_versions(args.prepared)
    queries = []
    for row in models.itertuples(index=False):
        if row.available < 8 or '/' not in row.model or row.model.startswith('mteb/baseline'):
            continue
        revision = row.model_revision
        if re.fullmatch('[a-f0-9]{40}',revision):
            queries.append((row.model,revision,'evaluated_revision'))
        elif row.model in meta.index and isinstance(known := meta.loc[row.model, 'revision'], str) and re.fullmatch('[a-f0-9]{40}',known):
            queries.append((row.model,known,'registry_revision_for_external'))
        else:
            queries.append((row.model,None,'unmatched_default_branch'))
    with ThreadPoolExecutor(max_workers=16) as pool:
        records = list(pool.map(fetch, queries))
        if args.parents:
            queried = {item['model'].lower() for item in records}
            for _ in range(2):
                parents = sorted({p for item in records for p in item.get('base_models',[])
                                  if p.lower() not in queried})
                if not parents:
                    break
                records.extend(pool.map(fetch, [(m,None,'parent_default_branch') for m in parents]))
                queried.update(m.lower() for m in parents)
    data = {'retrieved_utc': datetime.now(timezone.utc).isoformat(), 'records': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
    print(pd.DataFrame(records).groupby(['regime','status']).size().to_string())


if __name__ == '__main__':
    main()
