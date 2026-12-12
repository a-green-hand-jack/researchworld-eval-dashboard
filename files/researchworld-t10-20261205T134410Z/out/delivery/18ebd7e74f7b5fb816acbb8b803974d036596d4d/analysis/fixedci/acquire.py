"""Acquire a declared public input without silently switching datasets."""
import argparse
from pathlib import Path
import subprocess
from urllib.request import urlretrieve

from .cases import ARCHIVES, read_archive, sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--source',choices=(*ARCHIVES,'wine-red'),default='galaxies')
    a=p.parse_args()
    a.data.mkdir(parents=True,exist_ok=True)
    if a.source in ARCHIVES:
        dest=a.data/(a.source+'.npz')
        if not dest.exists():
            subprocess.run(['gdown',ARCHIVES[a.source],'-O',str(dest)],check=True)
        y,_,digest=read_archive(dest,a.source)
        print(f'{a.source}: {len(y)} rows; SHA-256 {digest}')
    else:
        dest=a.data/'wine-quality.zip'
        if not dest.exists():
            urlretrieve('https://archive.ics.uci.edu/static/public/186/wine+quality.zip',dest)
        print(f'{a.source}: SHA-256 {sha(dest)}')


if __name__=='__main__':
    main()
