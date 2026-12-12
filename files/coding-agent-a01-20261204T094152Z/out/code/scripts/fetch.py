"""Fetch only the upstream summary inputs; verify every byte against a locked manifest."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
import time

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/manifest.json'
HELM_PREFIX = 'mmlu/benchmark_output/releases/v1.13.0/'
HELM_BASE = 'https://storage.googleapis.com/crfm-helm-public/'
OPEN_SHA = '9c09a7cae43334062a82cb164f2ef255013dafa2'
OPEN = ('https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/' +
        OPEN_SHA + '/data/train-00000-of-00001.parquet')


def download(url):
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'multitask-score-audit/1.0'}),
                         timeout=60) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def discover():
    url = ('https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?prefix=' +
           quote(HELM_PREFIX + 'groups/json/mmlu_mmlu_subject:', safe='') +
           '&maxResults=300&fields=items(name),nextPageToken')
    index = json.loads(download(url))
    assert not index.get('nextPageToken') and len(index['items']) == 57
    rows = [dict(path='data/vendor/open.parquet', url=OPEN),
            dict(path='data/vendor/helm/summary.json', url=HELM_BASE + HELM_PREFIX + 'summary.json')]
    for name in sorted(i['name'] for i in index['items']):
        subject = name.split(':')[-1]
        assert subject.endswith('.json')
        rows.append(dict(path='data/vendor/helm/' + subject, url=HELM_BASE + quote(name, safe='/:')))
    return rows


def acquire(row):
    path = ROOT / row['path']
    contents = path.read_bytes() if path.exists() else download(row['url'])
    sha = hashlib.sha256(contents).hexdigest()
    if 'sha256' in row and (row['sha256'] != sha or row['bytes'] != len(contents)):
        raise ValueError(f'Input checksum mismatch for {path}; remove file and retry')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
    return dict(row, sha256=sha, bytes=len(contents))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initialize-manifest', action='store_true',
                        help='For initial provenance capture only, not for reproduction')
    args = parser.parse_args()
    if args.initialize_manifest and MANIFEST.exists():
        parser.error('Refusing to overwrite an existing manifest')
    manifest = (dict(helm={'release': 'v1.13.0', 'release_date': '2025-01-10'},
                     open={'commit': OPEN_SHA, 'commit_date': '2025-03-20'},
                     retrieval_date=time.strftime('%Y-%m-%d', time.gmtime()), files=discover())
                if args.initialize_manifest else json.loads(MANIFEST.read_text()))
    with ThreadPoolExecutor(8) as pool:
        manifest['files'] = list(pool.map(acquire, manifest['files']))
    if args.initialize_manifest:
        MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f"Verified {len(manifest['files'])} files, {sum(f['bytes'] for f in manifest['files']):,} bytes")


if __name__ == '__main__':
    main()
