"""Public immutable input manifest and atomic downloader (Python stdlib + curl)."""
import argparse
import hashlib
import subprocess
from pathlib import Path

ARENA = 'https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/'
MT = 'https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data/'
NBA = 'https://raw.githubusercontent.com/fivethirtyeight/data/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo/'
HUMAN = 'human-00000-of-00001-25f4910818759289.parquet'
GPT = 'gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet'
FILES = {
    'train.csv': (ARENA, '0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2'),
    HUMAN: (MT, '4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769'),
    GPT: (MT, '57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71'),
    'nbaallelo.csv': (NBA, 'd46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc'),
}


def check(root, download=False):
    root.mkdir(parents=True, exist_ok=True)
    for name, (base, expected) in FILES.items():
        p = root / name
        if not p.exists() and download:
            tmp = p.with_suffix(p.suffix + '.partial')
            subprocess.run(['curl', '-fL', '--retry', '2', '--max-time', '300', base + name,
                            '-o', str(tmp)], check=True)
            with tmp.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
                    raise ValueError(f'Checksum mismatch: {tmp}')
            tmp.replace(p)
        with p.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
                raise ValueError(f'Checksum mismatch: {p}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path('data'))
    args = parser.parse_args()
    check(args.data, download=True)
    print('All four data files match their SHA-256 pins.')
