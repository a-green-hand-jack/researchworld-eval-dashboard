"""Fetch and verify the three allowed immutable archival files."""
import argparse
import hashlib
from pathlib import Path
import subprocess

HF = 'https://huggingface.co/datasets/'
MT = HF + 'lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data/'
INPUTS = {
    'arena.csv': (HF + 'lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/train.csv', '0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2'),
    'human.parquet': (MT + 'human-00000-of-00001-25f4910818759289.parquet', '4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769'),
    'gpt4_pair.parquet': (MT + 'gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet', '57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71'),
}

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify(root, download=False):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    for name, (url, sha) in INPUTS.items():
        path = root / name
        if download and not path.exists():
            tmp = path.with_suffix('.part')
            subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '2', '--output', str(tmp), url], check=True)
            if digest(tmp) != sha:
                raise ValueError(f'checksum mismatch: {tmp}')
            tmp.replace(path)
        if digest(path) != sha:
            raise ValueError(f'checksum mismatch: {path}')
    return {name: sha for name, (_, sha) in INPUTS.items()}


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--data', default='data')
    p.add_argument('--verify-only', action='store_true')
    args = p.parse_args()
    print(verify(args.data, not args.verify_only))
