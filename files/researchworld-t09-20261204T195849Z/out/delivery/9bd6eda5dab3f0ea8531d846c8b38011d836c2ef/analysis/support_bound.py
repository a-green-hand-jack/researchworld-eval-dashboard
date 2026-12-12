#!/usr/bin/env python3
"""Graph-specific union bound for P(max concordance <= .75), node coins only."""
import argparse, json
import numpy as np
from scipy.stats import binom
from simulation import graph

p=argparse.ArgumentParser(); p.add_argument('--graph',default='sbm_dense'); p.add_argument('--seed',type=int,default=1); a=p.parse_args()
A,d,lab=graph(a.graph,a.seed)
# Conditional on own treatment, each neighbor agrees independently with probability .5.
tail=binom.sf(np.floor(.75*d),d,.5)
print(json.dumps({'graph':a.graph,'seed':a.seed,'degree_min':int(d.min()),'sum_binomial_tails':float(tail.sum()),'support_probability_lower_bound':float(max(0,1-tail.sum()))},indent=2))
