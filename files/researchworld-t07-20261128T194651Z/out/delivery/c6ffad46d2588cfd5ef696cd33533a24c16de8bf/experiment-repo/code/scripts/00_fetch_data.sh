#!/usr/bin/env bash
# Fetch the pinned benchmark-prediction checkout (scores + the `benchpred` package) and verify the data files.
#   bash code/scripts/00_fetch_data.sh TARGET_DIR      (default data/bp)
# Afterwards: export BP_DATA=TARGET_DIR/data BP_PKG=TARGET_DIR
set -euo pipefail
T=${1:-data/bp}
if [ ! -d "$T/.git" ]; then git clone https://github.com/socialfoundations/benchmark-prediction "$T"; fi
git -C "$T" checkout 55faff496947789f94e6b5908c77cbc3e84f81ad
HERE=$(cd "$(dirname "$0")" && pwd)
( cd "$T/data" && sha256sum -c "$HERE/../../results/audit/data_checksums.sha256" )
