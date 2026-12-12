import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))
from compconf.grid import *
tab = build_regimes('results/theta_tab.json')
tasks = tasks_continuous(tab, reps=12, block=3, n_cals=(500,), kinds=("LN-het", "DIR", "MIX"), tag="pilot")
os.makedirs('results/pilot', exist_ok=True)
run_queue(tasks, 'results/pilot', 4)
