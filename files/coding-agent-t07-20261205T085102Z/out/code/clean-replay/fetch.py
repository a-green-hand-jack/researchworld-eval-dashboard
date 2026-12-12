"""Fetch only the pinned inputs used here. Never deserialize an unchecked download."""
from pathlib import Path
import argparse
import hashlib
import urllib.request
from urllib.error import URLError
from concurrent.futures import ThreadPoolExecutor
import time

COMMIT = '55faff496947789f94e6b5908c77cbc3e84f81ad'
BASE = f'https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/{COMMIT}/data/'


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dest',default='upstream/data'); cli.add_argument('--check',action='store_true')
    args=cli.parse_args(); root=Path(args.dest)
    pairs=[line.split() for line in Path(__file__).with_name('data.sha256').read_text().splitlines()]
    def one(pair):
        sha,name=pair; p=root/name
        if not p.is_file() and not args.check:
            p.parent.mkdir(parents=True,exist_ok=True)
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(BASE+name,timeout=90) as r:
                        content=r.read()
                    break
                except (URLError, TimeoutError):
                    if attempt==2: raise
                    time.sleep(attempt+1)
            assert hashlib.sha256(content).hexdigest()==sha, name
            tmp=p.with_suffix('.tmp'); tmp.write_bytes(content); tmp.replace(p)
        assert hashlib.sha256(p.read_bytes()).hexdigest()==sha, name
        return name
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name in pool.map(one,pairs): print(name)


if __name__=='__main__': main()
