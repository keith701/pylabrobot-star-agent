"""Corning 3788 - 96-well clear round (U) bottom polystyrene assay plate, 360 uL.

UNVERIFIED on the STAR. Dimensions come from the lab's Opentrons labware definition
`corning_round_assay_96.json` (Z:\\Lab Resources\\Opentrons Protocols\\corning_round_assay_96\\,
brandId 3788).

Converting the Opentrons numbers (well centres measured from the plate's front-left corner; `z` =
inside floor of the well above the plate base; `depth` = inside depth from the floor to the top):
  A1 centre from left  = x                  = 14.3
  A1 centre from back  = yDimension - y(A1) = 85.5 - 74.3 = 11.2
  inside floor height  = z                  = 2.9   (= well_base_z + bottom_thickness)
  well top             = z + depth          = 2.9 + 11.3 = 14.2 (= plate height)
The Opentrons file gives only the inside floor height, not the floor thickness. The STAR only uses
their sum (well_base_z + bottom_thickness), so the 1.55 mm floor is borrowed from PyLabRobot's
celltreat_96_wellplate_350uL_Ub and well_base_z is set so that the sum is 2.9 mm.
"""

from pylabrobot.resources import Plate
from pylabrobot.resources.well import WellBottomType

from star_agent.labware import LabwareEntry, make_plate

_FLOOR = 1.55  # mm, borrowed (see docstring); only the inside floor height (2.9 mm) matters
_INSIDE_FLOOR_Z = 2.9  # mm, Opentrons "z"
_PLATE_Z = 14.2  # mm, Opentrons "zDimension"


def cor_96_wellplate_360uL_Ub(name: str) -> Plate:
  return make_plate(
    name,
    model=cor_96_wellplate_360uL_Ub.__name__,
    # footprint (mm) - Opentrons definition
    size_x=127.8,
    size_y=85.5,
    size_z=_PLATE_Z,
    # grid - Opentrons definition (A1 at x 14.3, y 74.3 from the front-left corner; 9 mm pitch)
    num_cols=12,
    num_rows=8,
    a1_centre_from_left=14.3,
    a1_centre_from_back=85.5 - 74.3,
    pitch_x=9.0,
    pitch_y=9.0,
    # wells - Opentrons: circular, 6.35 mm diameter, 11.3 mm inside depth, floor at 2.9 mm
    well_size_x=6.35,
    well_size_y=6.35,
    well_base_z=_INSIDE_FLOOR_Z - _FLOOR,
    well_depth=_PLATE_Z - (_INSIDE_FLOOR_Z - _FLOOR),
    bottom_thickness=_FLOOR,
    bottom_type=WellBottomType.U,  # Opentrons wellBottomShape "u"
    max_volume=360,  # Opentrons totalLiquidVolume
    round_wells=True,
  )


LABWARE = LabwareEntry(
  factory=cor_96_wellplate_360uL_Ub,
  description="Corning 3788 96-well clear round-bottom polystyrene assay plate, 360 uL",
  source=(
    "Lab Opentrons definition corning_round_assay_96.json (brandId 3788), converted 2026-11-25; "
    "floor thickness 1.55 mm borrowed from PyLabRobot celltreat_96_wellplate_350uL_Ub (inside "
    "floor height kept at 2.9 mm from the Opentrons file)."
  ),
  verified=False,
)
