"""python -m star_agent.labware [search]  - list custom labware (and search PyLabRobot's library)."""

import sys

from star_agent.labware import _main

_main(sys.argv[1:])
