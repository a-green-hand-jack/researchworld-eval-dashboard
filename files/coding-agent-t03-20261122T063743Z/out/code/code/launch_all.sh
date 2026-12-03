#!/bin/bash
# prep (cached) -> reference -> main grid. Resumable.
cd /work
. .venv/bin/activate
python -I code/run_main.py prep --seed 0
python -I code/run_main.py ref  --seed 0
python -I code/run_main.py main --seed 0
