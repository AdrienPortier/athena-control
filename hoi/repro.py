"""One seed, one result.

The engine walks sets of country tags, whose order Python draws anew at every start: with the same
seed two launches diverged. Entry points call `pin()`, which restarts them with a fixed order.
"""
import os
import subprocess
import sys


def pin():
    if os.environ.get("PYTHONHASHSEED") != "0":
        sys.exit(subprocess.call([sys.executable] + sys.orig_argv[1:], env=dict(os.environ, PYTHONHASHSEED="0")))
