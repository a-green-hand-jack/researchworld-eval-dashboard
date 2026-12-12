#!/usr/bin/env bash
# Run with Python 3.11. Use the preinstalled pinned dependencies when available;
# otherwise create a local venv (pip needs an index or configured wheelhouse).
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
unset PYTHONPATH PYTHONHOME

python_bin="${PYTHON:-python3}"
have_dependencies() {
    "$1" - <<'PY'
from importlib.metadata import version
from pathlib import Path

try:
    for line in Path('exp_bench_requirements.txt').read_text().splitlines():
        name, expected = line.split('==')
        if version(name) != expected:
            raise SystemExit(1)
    from causallearn.search.ScoreBased.GES import ges
except ImportError:
    raise SystemExit(1)
PY
}

if ! have_dependencies "$python_bin"; then
    venv_dir="$PWD/.venv-exp-bench"
    if [[ ! -x "$venv_dir/bin/python" ]]; then
        "$python_bin" -m venv "$venv_dir"
    fi
    python_bin="$venv_dir/bin/python"
    if ! have_dependencies "$python_bin"; then
        "$python_bin" -m pip install -r exp_bench_requirements.txt
    fi
fi

exec "$python_bin" exp_bench_ges.py
