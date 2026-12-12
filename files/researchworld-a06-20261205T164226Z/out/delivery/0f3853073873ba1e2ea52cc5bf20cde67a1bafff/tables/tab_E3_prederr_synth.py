"""Synthetic-arm variant of Table 1 (appendix): the same table as tab_E3_prederr.py on results/pred_err_synth.csv."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tab_E3_prederr


def main():
    tab_E3_prederr.main("synth")


if __name__ == "__main__":
    main()
