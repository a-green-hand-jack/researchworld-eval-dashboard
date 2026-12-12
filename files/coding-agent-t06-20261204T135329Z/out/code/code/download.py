#!/usr/bin/env python3
"""Download/verify pinned raw inputs. Data are not redistributed."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARENA = 'https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/'
MT = 'https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data/'
NBA = 'https://raw.githubusercontent.com/fivethirtyeight/data/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo/'
FILES = {
    'arena.csv': (ARENA+'train.csv', '0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2'),
    'mt_human.parquet': (MT+'human-00000-of-00001-25f4910818759289.parquet', '4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769'),
    'mt_gpt4.parquet': (MT+'gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet', '57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71'),
    'nba.csv': (NBA+'nbaallelo.csv', 'd46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc'),
}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify-only', action='store_true')
    args = ap.parse_args()
    folder = ROOT / 'data'
    folder.mkdir(exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = folder / name
        if not path.exists() and not args.verify_only:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                incoming = Path(tmp) / name
                subprocess.run(['curl', '-fLsS', '--retry', '3', '--max-time', '180', url,
                                '-o', str(incoming)], check=True)
                if digest(incoming) != expected:
                    raise ValueError(f'Checksum mismatch while downloading {name}')
                incoming.replace(path)
        if digest(path) != expected:
            raise ValueError(f'Checksum mismatch: {path}; remove it and rerun')
        print(f'{expected}  {path.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
