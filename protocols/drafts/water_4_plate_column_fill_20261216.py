"""
What it does
  1. Uses 8 channels to transfer 100 uL of water from source column 1 into column 1 of
     destination plate 1.
  2. Uses the same set of 300 uL tips to collect 100 uL from source columns 2, 3 and 4.
  3. Dispenses 100 uL from the tips into column 1 of destination plates 2, 3 and 4.
  4. Discards the tips at the end. No mixing.

Status: draft
"""

# %% Parameters
PARAMS = {
  "source_volume_per_well": 200.0,  # uL of water initially in every source well
  "transfer_volume": 100.0,  # uL into each destination column
  "source_columns": [1, 2, 3, 4],  # source column for each destination plate
  "destination_column": 1,
  "liquids": {
    "source_plate": "Water, 200 uL in every well",
    "destination_plate_1": "Empty, receive 100 uL in column 1",
    "destination_plate_2": "Empty, receive 100 uL in column 1",
    "destination_plate_3": "Empty, receive 100 uL in column 1",
    "destination_plate_4": "Empty, receive 100 uL in column 1",
  },
}

ROWS = "ABCDEFGH"
CHANNELS = list(range(8))

# %% Deck
from pylabrobot.resources import hamilton_96_tiprack_300uL_filter  # noqa: E402

from star_agent.deck import DeckPlan  # noqa: E402
from star_agent.labware import cor_96_wellplate_360uL_Ub  # noqa: E402


def plan(params):
  """Check parameters and return the normalised values."""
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
  if params["source_volume_per_well"] < 100.0:
    raise ValueError("Each source well must start with at least 100 uL.")
  if params["source_volume_per_well"] < 200.0:
    raise ValueError("This run removes 100 uL from four source columns; use at least 200 uL per well.")
  return params


def build_deck(params):
  plan(params)
  deck_plan = DeckPlan()
  deck_plan.add(
    hamilton_96_tiprack_300uL_filter(name="transfer_tips"),
    role="tips",
  )
  source = deck_plan.add(
    cor_96_wellplate_360uL_Ub(name="source_plate"),
    role="source",
  )
  source.set_well_volumes([params["source_volume_per_well"]] * 96)
  for i in (1, 2):
    deck_plan.add(
      cor_96_wellplate_360uL_Ub(name=f"destination_plate_{i}"),
      role="destination",
      carrier_group="destination_rail_1",
      position=1 if i == 1 else 5,
    )
  for i in (3, 4):
    deck_plan.add(
      cor_96_wellplate_360uL_Ub(name=f"destination_plate_{i}"),
      role="destination",
      carrier_group="destination_rail_2",
      position=1 if i == 3 else 5,
    )
  return deck_plan.build()


# %% Protocol
from star_agent.helpers import column, next_tips  # noqa: E402
from star_agent.liquids import liquid_kwargs  # noqa: E402


async def protocol(lh, params):
  p = plan(params)
  get = lh.deck.get_resource
  source = get("source_plate")
  destinations = [get(f"destination_plate_{i}") for i in range(1, 5)]
  tip_rack = get("transfer_tips")
  volume = p["transfer_volume"]
  destination_column = p["destination_column"]

  await lh.pick_up_tips(next_tips([tip_rack]), use_channels=CHANNELS)
  kw = liquid_kwargs(lh, "water", CHANNELS, mode="jet_part")

  first_source = p["source_columns"][0]
  await lh.aspirate(
    column(source, first_source),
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

  for source_column in p["source_columns"][1:]:
    await lh.aspirate(
      column(source, source_column),
      vols=[volume] * 8,
      use_channels=CHANNELS,
      **kw,
    )

  for destination in destinations[1:]:
    await lh.dispense(
      column(destination, destination_column),
      vols=[volume] * 8,
      use_channels=CHANNELS,
      **kw,
    )

  await lh.discard_tips()


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
