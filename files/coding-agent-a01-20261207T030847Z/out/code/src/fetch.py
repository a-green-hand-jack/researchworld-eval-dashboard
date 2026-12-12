"""Download only pinned public aggregate score files; hashes are checked on replay."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import argparse
import json
import subprocess

BASE = 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/'
OPEN = ('https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/'
        '9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet')
INDEX = ('https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?'
         'prefix=mmlu%2Fbenchmark_output%2Freleases%2Fv1.13.0%2Fgroups%2Fjson%2F&fields=items%2Fname')
RAW = Path('data/raw')
PIN = Path('data/sources.json')


def fetch(path, url):
    path = RAW/path
    if not path.exists():
        part = path.with_suffix('.part')
        subprocess.run(['curl', '-fLsS', '--retry', '3', '--max-time', '90', url, '-o', str(part)], check=True)
        part.replace(path)
    return sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--initialize', action='store_true', help='create first-use hash pin; not used to replay')
    p.add_argument('--verify-only', action='store_true')
    args = p.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    if args.initialize:
        if PIN.exists():
            raise ValueError('refusing to overwrite pin')
        fetch('helm_index.json', INDEX)
        names = [i['name'].rsplit('/',1)[1] for i in json.loads((RAW/'helm_index.json').read_text())['items']]
        names = sorted(n for n in names if n.startswith('mmlu_mmlu_subject:'))
        assert len(names)==57
        urls = {'summary.json':BASE+'summary.json', 'open.parquet':OPEN}
        urls.update({n:BASE+'groups/json/'+n for n in names})
        with ThreadPoolExecutor(8) as pool:
            hashes = list(pool.map(lambda x: fetch(*x), urls.items()))
        PIN.write_text(json.dumps({n:{'url':u,'sha256':h} for (n,u),h in zip(urls.items(),hashes)},indent=2)+'\n')
    else:
        pins = json.loads(PIN.read_text())
        def check(x):
            n, info = x
            digest = (sha256((RAW/n).read_bytes()).hexdigest() if args.verify_only else fetch(n,info['url']))
            if digest != info['sha256']:
                raise ValueError(f'{n}: changed bytes, expected {info["sha256"]}, got {digest}')
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(check,pins.items()))
        print(f'Verified {len(pins)} pinned files')

if __name__ == '__main__':
    main()
