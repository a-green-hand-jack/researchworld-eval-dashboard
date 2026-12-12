"""Post-hoc additional MTEB split/partition seeds; keep every per-cell result."""
import os,sys,shutil
from pathlib import Path
import experiment,summarize
seed=int(sys.argv[1]); root=Path.cwd(); work=root/'seedruns'/str(seed); work.mkdir(parents=True,exist_ok=True)
link=work/'data'
if not link.exists(): link.symlink_to(root/'data',target_is_directory=True)
os.chdir(work); experiment.SEED=seed; experiment.run('mteb'); summarize.main('mteb')
source=work/'outputs'/'mteb'; dest=root/'outputs'/'mteb'/f'seed_{seed}'; dest.mkdir(parents=True,exist_ok=True)
for name in ['cases_blocked.parquet','cases_row.parquet','panels.csv','primary.json','summary.csv','family_metrics.csv']:
 shutil.copy2(source/name,dest/name)
