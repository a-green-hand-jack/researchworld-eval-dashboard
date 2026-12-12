#!/bin/bash
# Fetch the pinned benchmark-prediction repository (MIT licence) holding the .jbl score matrices.
set -e
DEST=${1:-/hutian/data/bp}
if [ ! -d "$DEST/.git" ]; then git clone -q https://github.com/socialfoundations/benchmark-prediction "$DEST"; fi
cd "$DEST" && git checkout -q 55faff496947789f94e6b5908c77cbc3e84f81ad && git rev-parse HEAD
