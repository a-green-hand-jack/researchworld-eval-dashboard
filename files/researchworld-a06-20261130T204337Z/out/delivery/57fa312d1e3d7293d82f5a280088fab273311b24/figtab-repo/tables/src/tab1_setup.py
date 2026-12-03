"""Table 1: the setup of the study (booktabs tabular, set at \\linewidth).

usage: tab1_setup.py POOL.json PILOT.json SETUP.json OUT.tex
Reads: experiment-repo results/pool.json (sub-population, revision, pool size, mean tokens) and
results/pilot.json (pilot on items 0-399 x the first 40 configurations) and results/setup.json (branch statistic on the
real matrix: corrected SD of the true accuracies with bootstrap 90% CI, per read, and the tier).
The design constants below are those fixed in experiment-repo results/PROTOCOL.md v2.3 (pre-registered) and
code/README.md (grid, split, throughput screen); they are design and screen facts, not replay results.
Measured items/s and compute used are not in setup.json and are not in this version.
"""
import json
import sys
from decimal import ROUND_HALF_UP, Decimal


def pct(x):
    return str(Decimal(str(round(x * 100, 6))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


pool = json.load(open(sys.argv[1]))
pilot = json.load(open(sys.argv[2]))
setup = json.load(open(sys.argv[3]))
out = sys.argv[4]
rd = setup['reads']


def read(key):
    r = rd[key]
    lo, hi = r['sd_theta_ci90_pt']
    return f"{r['sd_theta_corrected_pt']:.2f} ({lo:.2f}--{hi:.2f})"


rows = [
    ("Model",
     "Qwen2.5-1.5B-Instruct, fp32, CPU; score = logits of the ten option letters, one forward pass per item. "
     "Qwen2.5-0.5B-Instruct rejected (15--16\\% in the screen, chance 10\\%)."),
    ("Screen",
     "One configuration, 100 test items of at most 150 tokens: 1.5B 32\\%, 0.5B 15--16\\%; "
     "1.5B takes 4.2--4.3 s per item on 4 threads."),
    ("Items",
     f"MMLU-Pro test items with question and options of at most {pool['maxlen']} Qwen tokens "
     f"({pool['eligible']} eligible, mean {pool['mean_tokens']:.0f} tokens); "
     f"pool of {pool['P']} drawn at random (seed {pool['seed']}), dataset revision {pool['revision'][:8]}."),
    ("Grid",
     "60 configurations = 5 instruction wordings $\\times$ 2 answer formats $\\times$ 6 demonstration sets "
     "(0, 1, 3, 5, 5, 8 demonstrations). Widening block (12 configurations, 0- and 5-shot each): options shown reversed or rotated, "
     "no instruction, answer prompt ``The correct option is'', and two labelled degraded prompts (mismatched instruction, wrong-letter demonstrations)."),
    ("Split",
     "Development: 20 configurations, items 0--999. Confirmation: the other 40 configurations, "
     "items 400--1999 ($P=1600$). The widening block adds 4 development and 8 confirmation configurations "
     "(fixed by seed before any replay), giving 24 and 48 on the widened grid; the 60-configuration results are reported alongside. "
     "Confirmation is independent of development in configurations, not in items."),
    ("Pilot",
     f"Items 0--399 $\\times$ the first {pilot['configs']} configurations: accuracy {pct(pilot['acc_min'])}--{pct(pilot['acc_max'])}\\% "
     f"(mean {pct(pilot['acc_mean'])}\\%, best {pct(pilot['acc_best'])}\\%). "
     f"SD of the configuration accuracies {pilot['sd_obs_pt']:.2f} pt, item-sampling noise {pilot['noise_s_pt']:.2f} pt, "
     f"the noise-corrected SD of the true accuracies is {pilot['sd_theta_corrected_pt']:.2f} pt "
     f"(bootstrap over items, 90\\% CI {pilot['sd_theta_ci90_pt'][0]:.2f}--{pilot['sd_theta_ci90_pt'][1]:.2f} pt; the estimator is truncated at 0), "
     "below the 1.5 pt threshold. "
     "By the pre-stated rule the widening block is added."),
    ("Spread",
     "Noise-corrected SD of the true accuracies over configurations, pt (bootstrap over items, 90\\% CI), "
     "on the complete rectangle of the matrix (items 400--999, 600 items; the protocol's 2000 items are not complete for every configuration): "
     f"60 configurations {read('rect_60 (items 400-999, 60 configs)')}, below 1.5 pt, so the grid was widened; "
     f"72 configurations {read('rect_72 (items 400-999, 72 configs)')}, still below 1.5 pt after widening. "
     "On each part's own items: confirmation 40 configurations "
     f"{read('confirm_40 (items 400-1999)')}, 48 configurations {read('confirm_48 (items 400-1999, widened)')}; "
     f"development 20 configurations {read('dev_20 (items 0-999)')}, 24 configurations {read('dev_24 (items 0-999, widened)')}."),
    ("Searches",
     "Random search over a pool of $K$ configurations ($K\\le 48$ on the widened grid, $K\\le 40$ on the 60-configuration grid; the largest $K$ is the whole confirmation grid) and successive halving; "
     "search set $n$ from 30 to 300."),
    ("Operating point",
     "$n=100$, $K=20$, random search, confirmation part."),
    ("Replicates",
     "600 per cell on the confirmation part, 300 on the development part."),
]

lines = [
    "\\begin{tabular}{@{}p{0.19\\linewidth}p{0.76\\linewidth}@{}}",
    "\\toprule",
    "Item & Setting \\\\",
    "\\midrule",
]
lines += [f"{a} & {b} \\\\" for a, b in rows]
lines += ["\\bottomrule", "\\end{tabular}", ""]
open(out, "w").write("\n".join(lines))
