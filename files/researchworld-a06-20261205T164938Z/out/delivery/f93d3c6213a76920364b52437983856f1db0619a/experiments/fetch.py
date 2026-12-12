#!/usr/bin/env python3
"""Fetch and verify exact public model weights and official dataset shards."""
import argparse
import hashlib
from pathlib import Path
import shutil
from urllib.request import urlopen

DATA_REPO = 'https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/b189ec765aa7ed75c8acfea42df31fdae71f97be/data/'
MODEL_REPO = 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/'
MODEL = 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
ASSETS = {
    'test.parquet': (DATA_REPO + 'test-00000-of-00001.parquet', '0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8'),
    'validation.parquet': (DATA_REPO + 'validation-00000-of-00001.parquet', '139423c23722e480c807ac4a191409a710cfce4eba744c1d641cf88e730e2078'),
    MODEL: (MODEL_REPO + MODEL + '?download=true', '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'),
}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--data-only',action='store_true')
    a = p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for name,(url,sha) in ASSETS.items():
        if a.data_only and name == MODEL:
            continue
        target = a.out / name
        if not target.exists():
            stage = target.with_suffix(target.suffix+'.part')
            with urlopen(url,timeout=120) as r, stage.open('wb') as f:
                shutil.copyfileobj(r,f,2**20)
            if digest(stage) != sha:
                raise ValueError(f'bad SHA-256: {stage}')
            stage.replace(target)
        if digest(target) != sha:
            raise ValueError(f'bad SHA-256: {target}')
        print(name, sha)


if __name__ == '__main__':
    main()
