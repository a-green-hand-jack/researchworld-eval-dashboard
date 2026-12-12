#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

# Use this checkout directly; only third-party dependencies need installation.
PYTHON=${PYTHON:-python3}
packages=(numpy==1.26.4 scipy==1.11.4 scikit-learn==1.3.2
          pandas==2.1.4 matplotlib==3.8.2 networkx==3.2.1 pydot==2.0.0
          tqdm==4.66.1 momentchi2==0.1.7 joblib==1.6.0 threadpoolctl==3.7.0)
if ! "$PYTHON" - "${packages[@]}" <<'PY'
import sys
from importlib.metadata import version, PackageNotFoundError
for requirement in sys.argv[1:]:
    package, wanted = requirement.split('==')
    try:
        if version(package) != wanted:
            sys.exit(1)
    except PackageNotFoundError:
        sys.exit(1)
PY
then
    "$PYTHON" -m venv --system-site-packages .bench_venv
    PYTHON=.bench_venv/bin/python
    "$PYTHON" -m pip install --no-cache-dir "${packages[@]}"
fi

export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONOPTIMIZE=0 PYTHONDONTWRITEBYTECODE=1
export MPLBACKEND=Agg MPLCONFIGDIR="$PWD/.bench_mplconfig"
mkdir -p "$MPLCONFIGDIR"
exec "$PYTHON" exp_bench.py "$@"
