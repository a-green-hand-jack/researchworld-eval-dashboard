#!/bin/bash
# wait for the last 1.5B chunk of the N=2000 pool, then stop the 1.5B job and start the 0.5B job (N=2000)
cd /work; . env/bin/activate
while [ ! -f cache/Qwen2.5-1.5B-Instruct/chunk_01975.npz ]; do sleep 20; done
kill 8381 8383 2>/dev/null; sleep 3
python code/run_matrix.py Qwen2.5-0.5B-Instruct 2000 > logs_0p5b.txt 2>&1
