"""TEMPLATE - copy this file to add a piece of labware. (Files starting with _ are not loaded.)

1. Copy to star_agent/labware/<model_name>.py, e.g. o2h_96_wellplate_200uL_Vb.py
   Name pattern: <maker>_<count>_<type>_<volume>_<bottom>  (Fb flat, Ub U, Vb V bottom)
2. Rename the function to the same name as the file.
3. Fill in the numbers from the datasheet (or measure them) and say where they came from.
4. Check:  python -m star_agent.labware          (it appears in the list)
           python -m pytest -q                  (every labware file is built and tested)
5. Leave verified=False until someone has checked it on the real STAR.

The example numbers below are Corning 3603 (360 uL flat bottom) and reproduce PyLabRobot's own
cor_96_wellplate_360uL_Fb to within 0.05 mm - a useful sanity check of the conversion.
"""

from pylabrobot.resources import Plate
from pylabrobot.resources.well import WellBottomType

from star_agent.labware import LabwareEntry, make_plate


def example_96_wellplate_360uL_Fb(name: str) -> Plate:
  return make_plate(
    name,
    model=example_96_wellplate_360uL_Fb.__name__,  # must equal the function name
    # footprint (mm)
    size_x=127.76,
    size_y=85.48,
    size_z=14.2,
    # grid
    num_cols=12,
    num_rows=8,
    a1_centre_from_left=14.3,  # plate left edge -> centre of A1
    a1_centre_from_back=11.24,  # plate back edge (row A side) -> centre of A1
    pitch_x=9.0,
    pitch_y=9.0,
    # wells
    well_size_x=6.86,  # inside size / diameter at the top
    well_size_y=6.86,
    well_depth=10.67,
    well_base_z=3.03,  # underside of the well above the plate base
    bottom_thickness=0.5,
    bottom_type=WellBottomType.FLAT,  # FLAT, U or V
    max_volume=360,
    round_wells=True,
  )


LABWARE = LabwareEntry(
  factory=example_96_wellplate_360uL_Fb,
  description="Example: Corning 3603 96-well 360 uL flat bottom",
  source="Corning 3603 datasheet, via PyLabRobot's cor_96_wellplate_360uL_Fb",
  verified=False,
)
