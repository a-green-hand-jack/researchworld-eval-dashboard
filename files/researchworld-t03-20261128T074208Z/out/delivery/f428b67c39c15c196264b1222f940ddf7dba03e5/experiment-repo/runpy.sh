#!/bin/bash
export LD_LIBRARY_PATH=/hutian/.mamba/lib:$LD_LIBRARY_PATH
cd "$(dirname "$0")"
exec python -W ignore "$@"
