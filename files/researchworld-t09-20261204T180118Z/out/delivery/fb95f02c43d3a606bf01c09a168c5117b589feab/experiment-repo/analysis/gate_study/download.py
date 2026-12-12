"""Download and verify the public graph archives without redistributing them."""
import argparse

from .graphs import SOURCES, acquire


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", default="data")
    args = p.parse_args()
    for family in SOURCES:
        print(acquire(family, args.data_dir, download=True))


if __name__ == "__main__":
    main()
