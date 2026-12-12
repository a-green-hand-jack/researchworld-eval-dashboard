#!/usr/bin/env python3
"""Optional network verification of explicit base_model declarations at selected immutable Hub revisions.

The experiment uses the saved ledger; the public Hub can remove models after collection.
No evaluation scores are requested here.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import urlopen

import pandas as pd


def lookup(pair):
    name, revision = pair
    url = f'https://huggingface.co/api/models/{quote(name, safe="/")}/revision/{revision}'
    row = dict(name=name, revision=revision, source=url, status='ok', parents=[], relation=None)
    try:
        with urlopen(url+'?expand[]=cardData&expand[]=sha', timeout=8) as f:
            js = json.load(f)
        if js.get('sha') != revision:
            row['status'] = 'revision_mismatch'
            return row
        card = js.get('cardData', {}) or {}
        par = card.get('base_model', []) or []
        row['parents'] = par if isinstance(par, list) else [par] if isinstance(par, str) else []
        row['relation'] = card.get('base_model_relation')
    except HTTPError as e:
        row['status'] = f'http_{e.code}'
    except (TimeoutError, URLError, ValueError):
        row['status'] = 'transport_or_json_failure'
    return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument('snapshot_catalogue', type=Path)
    p.add_argument('metadata', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    cat = pd.read_parquet(args.snapshot_catalogue)
    names = pd.read_parquet(args.metadata)
    ids = {(r['name'], r['revision']) for r in pd.concat([cat.loc[cat.targets>=8, ['name','revision']],
            names.loc[names.directory.isin(cat.loc[cat.targets>=8,'directory']), ['name','revision']]])
           .dropna().to_dict('records') if re.fullmatch(r'[\w.-]+/[\w.-]+',r['name'])
           and re.fullmatch(r'[a-f0-9]{40}',r['revision'])}
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lookup, sorted(ids)))
    args.out.write_text(''.join(json.dumps(r, sort_keys=True)+'\n' for r in results))


if __name__ == '__main__':
    main()
