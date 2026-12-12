"""Pinned acquisition; download only public score snapshots, without extracting archive paths."""
import argparse
import hashlib
from pathlib import Path
import subprocess

MTEB_REV = '6dabbcc68c28ea5f180ce7df79347b3ca9cc6383'
OPEN_REV = '9c09a7cae43334062a82cb164f2ef255013dafa2'
MTEB_REGISTRY_REV = '5a83aafe4e7140d0606b96f59448c704f31dbf76'
FILES = {
    'mteb.tar.gz': (f'https://codeload.github.com/embeddings-benchmark/results/tar.gz/{MTEB_REV}',
                   '84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f'),
    'open.parquet': (f'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/{OPEN_REV}/data/train-00000-of-00001.parquet',
                     'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'),
}


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify(path):
    _, expected = FILES[path.name]
    if sha256(path) != expected:
        raise ValueError(f'Checksum mismatch: {path}')


def acquire(directory):
    directory.mkdir(exist_ok=True, parents=True)
    for filename, (url, _) in FILES.items():
        out = directory / filename
        if not out.exists():
            temp = out.with_suffix('.download')
            subprocess.run(['curl', '--fail', '--location', '--retry', '3', '--silent', '--show-error', '--output', temp, url], check=True)
            if sha256(temp) != FILES[filename][1]:
                raise ValueError(f'Checksum mismatch: {temp}')
            temp.rename(out)
        verify(out)
        print(f'{out} {FILES[filename][1]}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    acquire(parser.parse_args().directory)
