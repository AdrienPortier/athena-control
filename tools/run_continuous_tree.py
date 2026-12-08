"""CLI runner for the 4-phase Continuous Piecewise-Policy Checkpointed Tree Search."""
import argparse
import os
import subprocess
import sys

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIM_DIR)

from hoi.continuous_tree import run_continuous_tree


def main():
    if os.environ.get("PYTHONHASHSEED") != "0":
        env = dict(os.environ, PYTHONHASHSEED="0")
        sys.exit(subprocess.call([sys.executable, *sys.argv], env=env))
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="GER")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--beam", type=int, default=4)
    ap.add_argument("--branches", type=int, nargs=4, default=[18, 5, 4, 3])
    ap.add_argument("--psi", default=os.path.join(SIM_DIR, "docs", "engine_evolution", "calibrated_psi0.json"))
    ap.add_argument("--no-domain-randomize", action="store_true")
    ns = ap.parse_args()

    run_continuous_tree(
        tag=ns.tag,
        workers=ns.workers,
        beam_width=ns.beam,
        branch_counts=tuple(ns.branches),
        psi_path=ns.psi,
        domain_randomize=not ns.no_domain_randomize,
    )


if __name__ == "__main__":
    main()
