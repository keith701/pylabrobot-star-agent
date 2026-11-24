"""Corning 3799 - 96-well clear round (U) bottom, TC-treated polystyrene microplate with lid.

UNVERIFIED. Only the bottom shape and well volume come from Corning; the dimensional drawing
could not be retrieved, so the footprint and grid are borrowed from Corning's standard 96-well
plate (3603, PyLabRobot's cor_96_wellplate_360uL_Fb) and the well z geometry from the most
similar U-bottom plate in PyLabRobot (celltreat_96_wellplate_350uL_Ub). Check the heights on the
real STAR (slow first run, watch tip depth) or measure with callipers before trusting it.
"""

from pylabrobot.resources import Plate
from pylabrobot.resources.well import WellBottomType

from star_agent.labware import LabwareEntry, make_plate


def cor_96_wellplate_330uL_Ub(name: str) -> Plate:
  return make_plate(
    name,
    model=cor_96_wellplate_330uL_Ub.__name__,
    # footprint (mm) - borrowed from Corning 3603 (cor_96_wellplate_360uL_Fb)
    size_x=127.76,
    size_y=85.48,
    size_z=14.2,
    # grid - borrowed from Corning 3603
    num_cols=12,
    num_rows=8,
    a1_centre_from_left=14.3,
    a1_centre_from_back=11.24,
    pitch_x=9.0,
    pitch_y=9.0,
    # wells - z geometry borrowed from celltreat_96_wellplate_350uL_Ub
    well_size_x=6.35,
    well_size_y=6.35,
    well_depth=10.04,
    well_base_z=1.92,
    bottom_thickness=1.55,
    bottom_type=WellBottomType.U,  # Corning: round bottom
    max_volume=330,  # Corning catalogue: 330 uL total well volume
    round_wells=True,
  )


LABWARE = LabwareEntry(
  factory=cor_96_wellplate_330uL_Ub,
  description="Corning 3799 96-well clear round-bottom TC-treated plate, 330 uL",
  source=(
    "Corning catalogue page for 3799 (round bottom, 330 uL well volume, working 75-200 uL); "
    "footprint/grid borrowed from PyLabRobot cor_96_wellplate_360uL_Fb (Corning 3603); "
    "well z geometry borrowed from PyLabRobot celltreat_96_wellplate_350uL_Ub. "
    "Agent, 2026-11-24 - not measured."
  ),
  verified=False,
)
