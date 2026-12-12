"""Appendix variant of Table 2 for real pool A: the same table as tab_E6_protocols.py (n = 200, K = 32, random search, alpha 0.10)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tab_E6_protocols


def main():
    tab_E6_protocols.main("A")


if __name__ == "__main__":
    main()
