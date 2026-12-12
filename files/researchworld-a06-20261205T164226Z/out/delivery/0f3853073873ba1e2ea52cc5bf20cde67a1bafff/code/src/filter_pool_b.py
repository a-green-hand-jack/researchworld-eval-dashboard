"""Reconstruction (written afterwards) of the mechanical filter that selected pool B's 80 instructions from `data/pool_b_instructions_raw.json`
(160 sampled instructions, in sampling order).  The filter that was actually used was run inline before scoring and was not saved; this rule
(reject an instruction that contains a question mark, a quotation mark, or an option list such as "A)", "(A)" or "[A]", then keep the first 80)
reproduces the 80 delivered instructions exactly (asserted), but gives 117 passing instructions where DESIGN section 1 records 116, so it is not
known to be the original rule.  usage: python3 filter_pool_b.py [DATA_DIR]"""
import json, re, sys, os

def passes(t):
    return not ("?" in t or re.search(r'["\u201c\u201d]', t) or re.search(r"\b[A-D]\)|\([A-D]\)|\[[A-D]\]", t))

if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    raw = json.load(open(os.path.join(d, "pool_b_instructions_raw.json"))); kept = json.load(open(os.path.join(d, "pool_b_instructions.json")))
    ok = [t for t in raw if passes(t)]
    print(len(raw), "raw;", len(ok), "pass;", "first 80 equal the delivered 80:", ok[:80] == kept)
    assert ok[:80] == kept
