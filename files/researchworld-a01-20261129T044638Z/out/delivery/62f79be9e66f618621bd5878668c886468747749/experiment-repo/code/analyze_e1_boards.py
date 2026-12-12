import numpy as np
import boards

def board_matrix(b):
    if b == "helm": return boards.helm()
    if b == "olb_sub": return boards.olb_sub()
    B = boards.olb(b != "olb_raw", "all" if b.endswith("_all") else "main")
    return B if b.endswith("_all") else boards.restrict(B, B["eligible"])
