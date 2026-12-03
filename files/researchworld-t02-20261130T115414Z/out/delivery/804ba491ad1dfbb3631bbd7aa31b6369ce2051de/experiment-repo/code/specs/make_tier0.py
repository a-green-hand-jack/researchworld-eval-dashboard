"""Tier 0: (a) transformer reference reproduction + engine validation vs the pilot; (b) seed-noise pilot for the MLP.
Seeds: 0 is the reference pilot seed (validation only), 10-14 are the Tier-0 seeds (neither exploratory 0-2 scan seeds nor confirmatory >=100)."""
import json, sys
tf = [dict(arch="tf", p=113, d=128, f=0.3, op="add", seed=s, cap=15000, tag="tier0_tfref") for s in (0, 10, 11, 12)]
json.dump(tf, open("specs/tier0_tfref.json", "w"))
for d in (32, 64, 128, 256):
    rs = [dict(arch="mlp", p=97, d=d, f=0.3, op="add", seed=s, cap=30000, tag="tier0_noise") for s in range(10, 15)]
    json.dump(rs, open(f"specs/tier0_noise_d{d}.json", "w"))
