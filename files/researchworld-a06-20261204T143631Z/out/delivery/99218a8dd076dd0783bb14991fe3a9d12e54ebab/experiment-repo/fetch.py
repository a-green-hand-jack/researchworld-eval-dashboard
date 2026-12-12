#!/usr/bin/env python3
"""Fetch pinned public inputs; range requests avoid transport timeouts on GGUF."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request
import zipfile

DATA_REV = 'b189ec765aa7ed75c8acfea42df31fdae71f97be'
MODEL_REV = '9217f5db79a29953eb74d5343926648285ec7e67'
GGUF = 'qwen2.5-0.5b-instruct-q4_0.gguf'
MODEL_REPO = 'Qwen/Qwen2.5-0.5B-Instruct-GGUF'
ENGINE = 'b6500'
EXPECTED = {
    'test.parquet': '0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8',
    'validation.parquet': '139423c23722e480c807ac4a191409a710cfce4eba744c1d641cf88e730e2078',
    'llama-b6500-bin-ubuntu-x64.zip': '716803084e565fe779bc2d01ea576c418be141f8fabac97509bc6d7c3cd786b2',
    'libgomp1_12.2.0-14+deb12u1_amd64.deb': '48fec46bda7f5b1638b9e959889bfbc20491247d402d120bb152687eb48143d7',
}


def fetch(url, path):
    if not path.exists():
        tmp = path.with_suffix(path.suffix + '.part')
        subprocess.run(['curl', '-fLsS', '--retry', '3', '--max-time', '120', url, '-o', str(tmp)], check=True)
        tmp.replace(path)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def model(directory):
    with urllib.request.urlopen(f'https://huggingface.co/api/models/{MODEL_REPO}/tree/{MODEL_REV}', timeout=30) as response:
        meta = next(x for x in json.load(response) if x['path'] == GGUF)
    name = directory / GGUF
    length, sha = meta['size'], meta['lfs']['oid']
    if name.exists() and name.stat().st_size == length and digest(name) == sha:
        return name
    url = f'https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REV}/{GGUF}'
    chunk = 8 * 1024 ** 2

    def get(start):
        end = min(start + chunk, length) - 1
        path = directory / f'{GGUF}.part{start}'
        if path.exists() and path.stat().st_size == end - start + 1:
            return path
        # Vary query by chunk, since some proxies cache HTTP 206 without Range.
        last = None
        for trial in range(3):
            try:
                req = urllib.request.Request(f'{url}?download=true&chunk={start}', headers={'Range': f'bytes={start}-{end}'})
                with urllib.request.urlopen(req, timeout=35) as r, path.open('wb') as f:
                    if r.headers.get('Content-Range') != f'bytes {start}-{end}/{length}':
                        raise ValueError(f'wrong chunk range: {r.headers.get("Content-Range")}')
                    shutil.copyfileobj(r, f)
                if path.stat().st_size != end - start + 1:
                    raise ValueError('incomplete chunk')
                return path
            except (OSError, ValueError) as e:
                last = e
                path.unlink(missing_ok=True)
        raise RuntimeError(f'failed range {start}-{end}') from last

    with ThreadPoolExecutor(12) as pool:
        parts = list(pool.map(get, range(0, length, chunk)))
    tmp = directory / f'{GGUF}.part'
    with tmp.open('wb') as f:
        for p in parts:
            with p.open('rb') as source:
                shutil.copyfileobj(source, f)
    if digest(tmp) != sha:
        raise ValueError('model SHA-256 does not match pinned LFS object')
    tmp.replace(name)
    for p in parts:
        p.unlink()
    return name


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('only', nargs='?', choices=['data', 'model', 'engine'])
    a = p.parse_args()
    a.directory.mkdir(parents=True, exist_ok=True)
    paths = []
    if a.only in (None, 'data'):
        root = f'https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/{DATA_REV}/data'
        for split in ['test', 'validation']:
            name = a.directory / f'{split}.parquet'
            fetch(f'{root}/{split}-00000-of-00001.parquet', name)
            paths.append(name)
    if a.only in (None, 'engine'):
        filename = f'llama-{ENGINE}-bin-ubuntu-x64.zip'
        name = a.directory / filename
        fetch(f'https://github.com/ggml-org/llama.cpp/releases/download/{ENGINE}/{filename}', name)
        if digest(name) != EXPECTED[filename]:
            raise ValueError('unexpected llama.cpp asset SHA-256')
        with zipfile.ZipFile(name) as z:
            for info in z.infolist():
                z.extract(info, a.directory)
                mode = info.external_attr >> 16
                if mode:
                    (a.directory / info.filename).chmod(mode & 0o777)
        paths.append(name)
        lib = a.directory / 'libgomp1_12.2.0-14+deb12u1_amd64.deb'
        fetch(f'https://deb.debian.org/debian/pool/main/g/gcc-12/{lib.name}',lib)
        if digest(lib) != EXPECTED[lib.name]:
            raise ValueError('unexpected libgomp Debian asset SHA-256')
        subprocess.run(['dpkg-deb','-x',str(lib),str(a.directory/'libgomp')],check=True)
        paths.append(lib)
    if a.only in (None, 'model'):
        paths.append(model(a.directory))
    for name in paths:
        sha = digest(name)
        assert sha == EXPECTED.get(name.name,sha), name
        print(sha, name)


if __name__ == '__main__':
    main()
