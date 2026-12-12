#!/bin/bash
# waits for the main grid, then runs the secondary grids one after the other (4 workers each)
cd /work/code
while pgrep -f "run_grid.py main" > /dev/null; do sleep 30; done
for g in sens tf long tasks mlp53; do
  /work/venv/bin/python run_grid.py $g 4 > ../results/$g.log 2>&1
done
