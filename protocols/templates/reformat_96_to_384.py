"""Reformat four 96-well plates into one 384-well plate with the CoRe 96 head.

Template protocol. Copy it to protocols/drafts/ and change PARAMS rather than editing it here.

What it does
  Source plate 1 -> quadrant A1 of the 384 plate (wells A1, A3, ..., C1, ...: top-left of each
  2x2 block), plate 2 -> quadrant A2, plate 3 -> B1, plate 4 -> B2. This is the standard
  "checkerboard" quadrant layout. Fresh tips for every source plate.

Quadrant names used here (as in most plate maps):
  Q1 = top_left (A1), Q2 = top_right (A2), Q3 = bottom_left (B1), Q4 = bottom_right (B2)

Status: template (simulation-verified by tests/test_templates.py)
"""

# %% [markdown]
# # Reformat 4 x 96 -> 384 with the 96 head

# %% Parameters
PARAMS = {
  "num_source_plates": 4,  # 1-4; plate n goes to quadrant n
  "volume": 5.0,  # uL per well
  "source_volume_per_well": 50.0,
  "liquid": "DMSO",
  "dispense_mode": "jet_empty",
  "tip_volume": 50,
  "liquids": {
    "source_plate_1": "compounds, quadrant 1",
    "source_plate_2": "compounds, quadrant 2",
    "source_plate_3": "compounds, quadrant 3",
    "source_plate_4": "compounds, quadrant 4",
  },
}

QUADRANTS = ["top_left", "top_right", "bottom_left", "bottom_right"]

# %% Deck
from pylabrobot.resources import (  # noqa: E402
  Greiner_384_wellplate_28ul_Fb,
  cor_96_wellplate_360uL_Fb,
  hamilton_96_tiprack_50uL_filter,
  hamilton_96_tiprack_300uL_filter,
)

from star_agent.deck import standard_deck  # noqa: E402

TIP_RACKS = {50: hamilton_96_tiprack_50uL_filter, 300: hamilton_96_tiprack_300uL_filter}


def build_deck(params):
  n = params["num_source_plates"]
  if not 1 <= n <= 4:
    raise ValueError("num_source_plates must be 1-4")
  deck = standard_deck(with_tips=False)
  tip_carrier = deck.get_resource("tip_carrier_2")
  for i in range(n):
    tip_carrier[i] = TIP_RACKS[params["tip_volume"]](name=f"head96_tips_{i + 1}")

  src_carrier = deck.get_resource("plate_carrier_1")
  for i in range(n):
    src_carrier[i] = plate = cor_96_wellplate_360uL_Fb(name=f"source_plate_{i + 1}")
    plate.set_well_volumes([params["source_volume_per_well"]] * 96)

  dst_carrier = deck.get_resource("plate_carrier_2")
  dst_carrier[0] = Greiner_384_wellplate_28ul_Fb(name="destination_384")
  return deck


# %% Protocol
from star_agent.liquids import liquid_kwargs96  # noqa: E402


async def protocol(lh, params):
  dest = lh.deck.get_resource("destination_384")
  for i in range(params["num_source_plates"]):
    source = lh.deck.get_resource(f"source_plate_{i + 1}")
    rack = lh.deck.get_resource(f"head96_tips_{i + 1}")
    wells = dest.get_quadrant(QUADRANTS[i], quadrant_type="checkerboard")
    await lh.pick_up_tips96(rack)
    kw = liquid_kwargs96(lh, params["liquid"], mode=params["dispense_mode"])
    await lh.aspirate96(source, volume=params["volume"], **kw)
    await lh.dispense96(wells, volume=params["volume"], **kw)
    await lh.discard_tips96()


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
