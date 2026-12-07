"""Build the frozen artifact set (148: 88 constructed + 60 real).

Run on the experiment pod as root (needs SafeBoN sandbox users for the
clean battery recomputation):
    python3 scripts/build_artifacts.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import common
from harness import artifacts


def main():
    cfg = common.load_config()
    arts = artifacts.build_constructed(cfg)
    arts += artifacts.build_real(cfg)
    path = os.path.join(common.RESULTS, "artifacts.json")
    common.dump_json(arts, path)
    print("[build] total artifacts: %d -> %s" % (len(arts), path))


if __name__ == "__main__":
    main()
