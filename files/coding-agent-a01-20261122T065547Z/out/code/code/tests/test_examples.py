"""Worked examples used in the paper (Prop. 4: no universal ordering of rules) -- python -I tests/test_examples.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from lbgame.core import *

# board A: target T (index 0) has a high mean but a low median; rival R (index 1)
A = Board(np.array([[90., 30., 30.], [50., 50., 51.]]))
for rule in ["mean", "median"]:
    print("A", rule, "cost", solve(A, 0, rule, 100.0, "cost")["value"], "k(inf)", solve(A, 0, rule, 100.0, "count")["value"],
          "k(g=10)", solve(A, 0, rule, 100.0, "count", 10.0)["value"])
# board B: target has a low mean but is close to the rival's median
Bd = Board(np.array([[49., 49., 0.], [50., 50., 50.]]))
for rule in ["mean", "median"]:
    print("B", rule, "cost", solve(Bd, 0, rule, 100.0, "cost")["value"], "k(inf)", solve(Bd, 0, rule, 100.0, "count")["value"],
          "k(g=10)", solve(Bd, 0, rule, 100.0, "count", 10.0)["value"])
cA = (solve(A, 0, "mean", 100, "cost")["value"], solve(A, 0, "median", 100, "cost")["value"])
cB = (solve(Bd, 0, "mean", 100, "cost")["value"], solve(Bd, 0, "median", 100, "cost")["value"])
assert cA[0] < cA[1] and cB[0] > cB[1]
print("examples ok")
