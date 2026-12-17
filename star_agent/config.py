"""Facts about the lab's Hamilton STAR. Update when the hardware changes.

Everything the agent assumes about the instrument lives here, so a change of hardware is a change
to this file (and to knowledge/hardware.md), not to every protocol.
"""

# Pipetting
NUM_CHANNELS = 8  # independent 1000 uL channels
HAS_96_HEAD = True  # CoRe 96 multi-probe head
HAS_ISWAP = False  # no plate-moving arm: protocols must never move plates
HAS_CORE_GRIPPER = False

# Tips the lab stocks, by maximal volume in uL. Both filtered and unfiltered are used, and the
# 96 head uses the same racks as the channels.
TIP_VOLUMES = (50, 300, 1000)

# Pinned PyLabRobot version on the dev PC. The STAR PC has 0.2.2, which star_agent does not
# support (see knowledge/star_pc_setup.md).
PYLABROBOT_VERSION = "1.0.0b1"
PYLABROBOT_COMMIT = "705a81251e6e1489fa1b226592151f3feaf47a3c"
