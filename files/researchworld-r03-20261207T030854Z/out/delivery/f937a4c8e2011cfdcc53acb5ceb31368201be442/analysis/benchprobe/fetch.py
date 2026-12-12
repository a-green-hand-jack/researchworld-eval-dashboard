"""Fetch the pinned data and the pinned MTEB task-definition reference."""
from pathlib import Path
import argparse
import hashlib
import subprocess

ASSETS = {
    'mteb.tar.gz': (
        'https://codeload.github.com/embeddings-benchmark/results/tar.gz/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383',
        '84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f'),
    'mteb_definitions.tar.gz': (
        'https://codeload.github.com/embeddings-benchmark/mteb/tar.gz/5a83aafe4e7140d0606b96f59448c704f31dbf76',
        'd9bca0bcaf3d18b02fac06e0933007b7be8c61e10f6b1bf3ef35c4d3c2aca1b5'),
    'oll.parquet': (
        'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet',
        'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
    'oll_card.md': (
        'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/README.md',
        '679356c3eb8167ae09fe9e46291c9f9b201ac303f20cfa3a9977e7ec43ce5133'),
}


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify(root, names=tuple(ASSETS)):
    for name in names:
        path = root / name
        if sha256(path) != ASSETS[name][1]:
            raise ValueError(f'{path}: SHA-256 does not match the pinned transport artifact')


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        a.raw.mkdir(parents=True, exist_ok=True)
        for name, (url, expected) in ASSETS.items():
            path = a.raw / name
            if path.exists():
                continue
            part = path.with_suffix(path.suffix + '.part')
            subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '2',
                            '--output', str(part), url], check=True)
            if sha256(part) != expected:
                raise ValueError(f'{name}: downloaded content differs from the pinned transport artifact')
            part.replace(path)
    verify(a.raw)


if __name__ == '__main__':
    main()
