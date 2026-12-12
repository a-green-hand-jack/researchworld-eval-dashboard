#!/bin/sh
# Fetch the frozen data (benchmark-prediction repo, MIT) at the commit the task fixes.
# usage: scripts/fetch_data.sh <empty dir>
set -e
D=${1:?target dir}
git clone -q --filter=blob:none https://github.com/socialfoundations/benchmark-prediction.git "$D"
git -C "$D" checkout -q 55faff496947789f94e6b5908c77cbc3e84f81ad
