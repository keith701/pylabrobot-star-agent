"""
What it does
  1. Uses 8 channels to transfer 100 uL of water from source column 1 into column 1 of
     destination plate 1.
  2. Uses the same set of 300 uL tips to collect 100 uL from source columns 2, 3 and 4.
  3. Dispenses 100 uL from the tips into column 1 of destination plates 2, 3 and 4.
  4. Discards the tips at the end. No mixing.

Status: draft

STANDALONE VERSION for the PC connected to the Hamilton STAR. It needs Python and PyLabRobot
only: nothing from star_agent, and no Claude or internet access. The plate definition, deck
layout and liquid settings are written out below.
Made from water_4_plate_column_fill_20261216.py: changes to that file do not reach this one.

How to run (from the folder holding this file)
  Simulate:  python water_4_plate_column_fill_20261216_standalone.py
  Real run:  add --hardware (simulates first, then asks you to type RUN)

Written for PyLabRobot 0.2.2, the version on the STAR PC. A real run also needs its USB support
(the pyusb and libusb-package packages).
"""

import argparse
import asyncio
import contextlib
import logging
import sys
import traceback

import pylabrobot
from pylabrobot.liquid_handling import LiquidHandler, Strictness, set_strictness
from pylabrobot.liquid_handling.backends.hamilton.STAR_backend import (
  DriveConfiguration,
  ExtendedConfiguration,
  MachineConfiguration,
  STARBackend,
)
from pylabrobot.liquid_handling.backends.hamilton.STAR_chatterbox import STARChatterboxBackend
from pylabrobot.liquid_handling.liquid_classes.hamilton.star import get_star_liquid_class
from pylabrobot.resources import (
  PLT_CAR_L5AC_A00,
  TIP_CAR_480_A00,
  Plate,
  STARDeck,
  Well,
  create_ordered_items_2d,
  hamilton_96_tiprack_300uL_filter,
  set_tip_tracking,
  set_volume_tracking,
)
from pylabrobot.resources.liquid import Liquid
from pylabrobot.resources.well import CrossSectionType, WellBottomType

# %% Parameters
PARAMS = {
  "source_volume_per_well": 200.0,  # uL of water initially in every source well
  "transfer_volume": 100.0,  # uL into each destination column
  "source_columns": [1, 2, 3, 4],  # source column for each destination plate
  "destination_column": 1,
}

CHANNELS = list(range(8))
PYLABROBOT_VERSION = "0.2.2"

# The plate dimensions below have not been checked on the real STAR. Until they have been, a real
# run also needs --accept-unverified-labware. Set to True once someone has checked them.
PLATE_VERIFIED = False


def plan(params):
  """Check parameters and return them."""
  if params["transfer_volume"] != 100.0:
    raise ValueError("This protocol is designed for 100 uL transfers.")
  if params["destination_column"] < 1 or params["destination_column"] > 12:
    raise ValueError("destination_column must be between 1 and 12.")
  if len(params["source_columns"]) != 4:
    raise ValueError("Exactly four source columns are required.")
  if len(set(params["source_columns"])) != 4:
    raise ValueError("Source columns must be different.")
  if any(col < 1 or col > 12 for col in params["source_columns"]):
    raise ValueError("Source columns must be between 1 and 12.")
  if params["source_volume_per_well"] < 200.0:
    raise ValueError("Use at least 200 uL per source well.")
  return params


# %% Labware
def cor_96_wellplate_360uL_Ub(name):
  """Corning 3788, 96-well clear round-bottom plate, 360 uL. All lengths in mm.

  From the lab's Opentrons definition corning_round_assay_96.json. The inside floor of the well
  is 2.9 mm above the plate base: well underside 1.35 + floor thickness 1.55.
  """
  return Plate(
    name=name,
    size_x=127.8,
    size_y=85.5,
    size_z=14.2,
    model="cor_96_wellplate_360uL_Ub",
    ordered_items=create_ordered_items_2d(
      Well,
      num_items_x=12,
      num_items_y=8,
      dx=14.3 - 6.35 / 2,  # left edge of well A1
      dy=74.3 - 7 * 9.0 - 6.35 / 2,  # front edge of well H1
      dz=2.9 - 1.55,  # underside of the wells
      item_dx=9.0,
      item_dy=9.0,
      size_x=6.35,
      size_y=6.35,
      size_z=14.2 - (2.9 - 1.55),
      material_z_thickness=1.55,
      bottom_type=WellBottomType.U,
      cross_section_type=CrossSectionType.CIRCLE,
      max_volume=360,
    ),
  )


# %% Deck
# Track = left edge of the carrier (PyLabRobot 0.2.2 calls it "rails"). Position 1 = FRONT of the carrier. Well A1 at the back left.
DECK_LOADING = """\
  Track  1: tip carrier (TIP_CAR_480_A00)
              position 1: transfer_tips, full rack of 300 uL filter tips
  Track  7: plate carrier (PLT_CAR_L5AC_A00)
              position 1: source_plate, {source_volume_per_well:g} uL water in every well
  Track 13: plate carrier (PLT_CAR_L5AC_A00)
              position 1: destination_plate_1, empty
              position 5: destination_plate_2, empty
  Track 19: plate carrier (PLT_CAR_L5AC_A00)
              position 1: destination_plate_3, empty
              position 5: destination_plate_4, empty
  All plates: Corning 3788 (96-well round bottom)"""


def build_deck(params):
  plan(params)
  deck = STARDeck()

  # In code, carrier[0] is position 1 (front) and carrier[4] is position 5 (back).
  tip_carrier = TIP_CAR_480_A00(name="tip_carrier_1")
  tip_carrier[0] = hamilton_96_tiprack_300uL_filter(name="transfer_tips")
  deck.assign_child_resource(tip_carrier, rails=1)

  source_carrier = PLT_CAR_L5AC_A00(name="plate_carrier_1")
  source_carrier[0] = source = cor_96_wellplate_360uL_Ub(name="source_plate")
  source.set_well_volumes([params["source_volume_per_well"]] * 96)
  deck.assign_child_resource(source_carrier, rails=7)

  destination_carrier_1 = PLT_CAR_L5AC_A00(name="plate_carrier_2")
  destination_carrier_1[0] = cor_96_wellplate_360uL_Ub(name="destination_plate_1")
  destination_carrier_1[4] = cor_96_wellplate_360uL_Ub(name="destination_plate_2")
  deck.assign_child_resource(destination_carrier_1, rails=13)

  destination_carrier_2 = PLT_CAR_L5AC_A00(name="plate_carrier_3")
  destination_carrier_2[0] = cor_96_wellplate_360uL_Ub(name="destination_plate_3")
  destination_carrier_2[4] = cor_96_wellplate_360uL_Ub(name="destination_plate_4")
  deck.assign_child_resource(destination_carrier_2, rails=19)

  return deck


# %% Helpers
def column(labware, number):
  """The 8 wells (or tip positions) of a column, A to H. Columns count from 1."""
  return [labware.get_item((row, number - 1)) for row in range(8)]


def water_jet_part():
  """Hamilton's settings for water, 300 uL filter tips, 'DispenseJet_Part', for 8 channels.

  Partial dispense: squirts out the set volume with no blow-out, so the rest stays in the tip.
  """
  liquid_class = get_star_liquid_class(
    tip_volume=360,  # what a "300 uL" filter tip holds in total
    is_core=False,
    is_tip=True,
    has_filter=True,
    liquid=Liquid.WATER,
    jet=True,
    blow_out=False,
  )
  if liquid_class is None:
    raise RuntimeError("PyLabRobot has no water settings for this tip. Check its version.")
  return {
    "hamilton_liquid_classes": [liquid_class] * 8,
    "jet": [True] * 8,
    "blow_out": [False] * 8,
  }


# %% Protocol
async def protocol(lh, params):
  p = plan(params)
  get = lh.deck.get_resource
  source = get("source_plate")
  destinations = [get(f"destination_plate_{i}") for i in range(1, 5)]
  tip_rack = get("transfer_tips")
  volume = p["transfer_volume"]
  destination_column = p["destination_column"]
  kw = water_jet_part()

  await lh.pick_up_tips(column(tip_rack, 1), use_channels=CHANNELS)

  # Source column 1 -> destination plate 1
  await lh.aspirate(
    column(source, p["source_columns"][0]),
    vols=[volume] * 8,
    use_channels=CHANNELS,
    **kw,
  )
  await lh.dispense(
    column(destinations[0], destination_column),
    vols=[volume] * 8,
    use_channels=CHANNELS,
    **kw,
  )

  # Collect from source columns 2, 3 and 4 (300 uL in each tip)...
  for source_column in p["source_columns"][1:]:
    await lh.aspirate(
      column(source, source_column),
      vols=[volume] * 8,
      use_channels=CHANNELS,
      **kw,
    )

  # ...then 100 uL into each of destination plates 2, 3 and 4
  for destination in destinations[1:]:
    await lh.dispense(
      column(destination, destination_column),
      vols=[volume] * 8,
      use_channels=CHANNELS,
      **kw,
    )

  await lh.discard_tips()


# %% Running it
def simulation_backend():
  """A pretend STAR set up like ours: 8 channels, 96 head, no plate-moving arm."""
  return STARChatterboxBackend(
    num_channels=8,
    machine_configuration=MachineConfiguration(
      pip_type_1000ul=True,
      kb_iswap_installed=False,
      auto_load_installed=True,
      num_pip_channels=8,
    ),
    extended_configuration=ExtendedConfiguration(
      left_x_drive_large=True,
      ka_core_96_head_installed=True,
      instrument_size_slots=54,
      auto_load_size_slots=54,
      tip_waste_x_position=800.0,
      left_x_drive=DriveConfiguration(iswap_installed=False, core_96_head_installed=True),
    ),
  )


def print_volumes(deck):
  """Print the calculated volume in every column that was used."""
  print("  Calculated volumes at the end (uL per well):")
  for name in ["source_plate"] + [f"destination_plate_{i}" for i in range(1, 5)]:
    plate = deck.get_resource(name)
    for number in range(1, 13):
      volumes = sorted({round(w.tracker.get_used_volume(), 2) for w in column(plate, number)})
      start = PARAMS["source_volume_per_well"] if name == "source_plate" else 0
      if volumes != [start]:
        print(f"    {name} column {number}: {', '.join(f'{v:g}' for v in volumes)}")


async def run(hardware):
  """Run once, simulated or real. Returns True if every step finished."""
  set_tip_tracking(True)
  set_volume_tracking(True)
  set_strictness(Strictness.STRICT)

  deck = build_deck(PARAMS)
  backend = STARBackend() if hardware else simulation_backend()
  lh = LiquidHandler(backend=backend, deck=deck)
  where = "HARDWARE RUN" if hardware else "SIMULATION"
  ok = False
  try:
    await lh.setup()
    await protocol(lh, PARAMS)
    ok = True
  except Exception as e:
    traceback.print_exc()
    print(f"\n{where} FAILED: {type(e).__name__}: {e}")
  finally:
    with contextlib.suppress(Exception):
      await lh.stop()
  if ok:
    print(f"\n{where} PASSED")
    print_volumes(deck)
  return ok


def operator_confirms(accept_unverified_labware):
  """Show what must be on the deck and ask the operator to type RUN."""
  if not PLATE_VERIFIED and not accept_unverified_labware:
    print(
      "\nNOT RUNNING ON HARDWARE: the Corning 3788 plate dimensions have not been checked on the "
      "STAR.\nCheck them first, or add --accept-unverified-labware."
    )
    return False
  print("\n*** REAL HARDWARE RUN ***\nLoad the deck exactly like this:\n")
  print(DECK_LOADING.format(**PARAMS))
  print(
    "\nBefore continuing: VENUS is closed, the tip waste is empty, nothing is loose on the deck\n"
    "and the front cover is closed.\n"
  )
  return input("Type RUN to start, anything else to cancel: ").strip() == "RUN"


def main():
  parser = argparse.ArgumentParser(description="Water column fill, 4 plates (simulates by default).")
  parser.add_argument("--hardware", action="store_true",
                      help="run on the real STAR (simulates first; asks for confirmation)")
  parser.add_argument("--accept-unverified-labware", action="store_true",
                      help="allow a real run although the plate dimensions are unchecked")
  args = parser.parse_args()
  logging.basicConfig(level=logging.WARNING)

  if pylabrobot.__version__ != PYLABROBOT_VERSION:
    print(f"This file was tested with PyLabRobot {PYLABROBOT_VERSION}, but this PC has "
          f"{pylabrobot.__version__}. Install the right version first.")
    sys.exit(1)

  if not asyncio.run(run(hardware=False)):
    sys.exit(1)
  if not args.hardware:
    print("\nDeck loading:\n" + DECK_LOADING.format(**PARAMS))
    return
  if not operator_confirms(args.accept_unverified_labware):
    print("Cancelled.")
    sys.exit(1)
  if not asyncio.run(run(hardware=True)):
    sys.exit(1)


if __name__ == "__main__":
  main()
