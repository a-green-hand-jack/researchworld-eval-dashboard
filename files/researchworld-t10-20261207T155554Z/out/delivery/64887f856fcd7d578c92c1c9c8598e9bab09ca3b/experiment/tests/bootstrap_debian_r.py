"""Non-root installer for the reference R runtime on Debian 12 amd64; no author code included."""
import argparse
from pathlib import Path
from subprocess import run
from urllib.request import urlretrieve
from auditstudy.data import verify

DEB='https://deb.debian.org/debian/pool/main/'
PACKAGES={
    'r/r-base/r-base-core_4.2.2.20221110-2_amd64.deb':'cfc8aafc639333d16d9019c7d498ced00fc3565b153682a9d9baa48b9eb96a38',
    'l/lapack/libblas3_3.11.0-2_amd64.deb':'9aae8058b8d02b800bdafc5b340614df1442a2d2abbc2d351947c0fdd67aa08a',
    'l/lapack/liblapack3_3.11.0-2_amd64.deb':'4cb4ba9c36ee0242d91c8bcd69286db59a6a0c86f8c522b72f5eb0053e127d7d',
    'g/gcc-12/libgomp1_12.2.0-14+deb12u1_amd64.deb':'48fec46bda7f5b1638b9e959889bfbc20491247d402d120bb152687eb48143d7',
    'g/gcc-12/libgfortran5_12.2.0-14+deb12u1_amd64.deb':'63d38775d20c425c1f00914b52167ae0e3b4639facdb0aa734877279fb716fbb',
    'g/gcc-12/libquadmath0_12.2.0-14+deb12u1_amd64.deb':'3f0c9a4c730da2fdab001cae596625438598fd2996d29d888feeb4c1cdc9011f',
}
WRAPPER='''#!/bin/bash
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export R_HOME="$root/usr/lib/R"
export LD_LIBRARY_PATH="$R_HOME/lib:$root/usr/lib/x86_64-linux-gnu:$root/usr/lib/x86_64-linux-gnu/blas:$root/usr/lib/x86_64-linux-gnu/lapack${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$R_HOME/bin/exec/R" --no-echo --no-restore --vanilla --file="$2" --args "${@:3}"
'''

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path); a=p.parse_args()
    root=a.output.resolve(); cache=a.cache or root/'downloads'; cache.mkdir(parents=True,exist_ok=True)
    for url,sha in PACKAGES.items():
        target=cache/url.rsplit('/',1)[1]
        if not target.exists():
            urlretrieve(DEB+url,target)
        verify(target,sha)
        run(['dpkg-deb','-x',target,root],check=True)
    conf=root/'usr/lib/R/etc'
    for name in ('Makeconf','Renviron.site','Rprofile.site','ldpaths','repositories','Renviron'):
        path=conf/name
        path.unlink(missing_ok=True)
        path.symlink_to('Renviron.ucf' if name=='Renviron' else root/'etc/R'/name)
    cmd=root/'Rscript'; cmd.write_text(WRAPPER); cmd.chmod(0o755)
    print(cmd)
