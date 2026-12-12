#!/usr/bin/env python3
"""Pinned original inputs; verify bytes even if already downloaded."""
import hashlib
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
A = 'https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/'
M = 'https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data/'
N = 'https://raw.githubusercontent.com/fivethirtyeight/data/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo/nbaallelo.csv'
SOURCES = {
    'arena55.csv': (A+'train.csv', '0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2'),
    'mt_human.parquet': (M+'human-00000-of-00001-25f4910818759289.parquet', '4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769'),
    'mt_gpt.parquet': (M+'gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet', '57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71'),
    'nba.csv': (N, 'd46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc'),
}


def sha(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify(data, download=False):
    for name, (url, expected) in SOURCES.items():
        p = data/name
        if not p.exists() and download:
            p.parent.mkdir(parents=True, exist_ok=True)
            part = p.with_suffix(p.suffix+'.part')
            subprocess.run(['curl','--retry','2','--max-time','300','-fLsS',url,'-o',str(part)], check=True)
            if sha(part) != expected:
                raise ValueError(f'SHA-256 mismatch: {part}')
            part.replace(p)
        if sha(p) != expected:
            raise ValueError(f'SHA-256 mismatch: {p}')
        print(name, expected, flush=True)


if __name__ == '__main__':
    verify(ROOT/'data', download=True)
