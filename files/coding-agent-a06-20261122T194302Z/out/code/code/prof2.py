import sys, cProfile, pstats
sys.path.insert(0, "/work/code")
from simlib import *
w = SynthWorld(K=90, tau=0.2)
cProfile.run('run_cell(w, 100, 90, "grid", 60, 1)', "/tmp/prof.out")
pstats.Stats("/tmp/prof.out").sort_stats("cumtime").print_stats(14)
