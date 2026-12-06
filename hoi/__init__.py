"""World simulator of Hearts of Iron IV built from the installed files. See PLAN.md.

Modules import the readers of the parent folder (clausewitz, gamedata).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
