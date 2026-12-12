"""Regenerate every figure and table fragment in figures/ from results/ (about 20 s)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_f1
import make_f2
import make_f3
import make_t3
import make_f4
import make_f6
import make_f7
import make_tables

if __name__ == "__main__":
    make_f1.main()
    make_f2.main_figure()
    make_f2.appendix_figure("helm", "HELM MMLU", "FA_F2_helm")
    make_f2.appendix_figure("ollb", "Open LLM Leaderboard", "FA_F2_ollb")
    make_f3.main()
    make_t3.t3a()
    make_t3.t3b()
    make_t3.t3c()
    make_f4.main()
    make_f6.main()
    make_f7.main()
    make_tables.main()
