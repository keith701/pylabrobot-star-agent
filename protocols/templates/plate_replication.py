"""Plate replication (stamping) with the CoRe 96 head: one source plate -> N copies.

Template protocol. Copy it to protocols/drafts/ and change PARAMS rather than editing it here.

What it does
  1. Picks up a full rack of tips on the 96 head.
  2. For each destination plate: aspirates `volume` from every source well and dispenses it into
     the same well of the destination (A1 -> A1, ... H12 -> H12). Optional mix after dispensing.
  3. Returns (or discards) the tips.

The same tips are reused for every copy because they only ever touch the source liquid. If the
destination plates already contain liquid that must not be carried back into the source, set
`fresh_tips_per_plate` to True.

Status: template (simulation-verified by tests/test_templates.py)
"""

# %% [markdown]
# # Plate replication with the 96 head
# Change the numbers in **Parameters**, then run the last cell.

# %% Parameters
PARAMS = {
  "num_copies": 3,  # destination plates (max 4 with this deck: plate_carrier_2 positions 1-4)
  "volume": 20.0,  # uL per well per copy
  "source_volume_per_well": 100.0,  # uL in each source well at the start
  "mix_cycles": 0,  # 0 = no mixing after dispense
  "mix_volume": 10.0,
  "fresh_tips_per_plate": False,
  "discard_tips": True,  # False = return tips to their rack
  "liquid": "water",  # ask the user: water/buffer, DMSO, serum, ...
  "dispense_mode": "jet_empty",
  "tip_volume": 50,  # 50, 300 or 1000; must be on the 96 head's liquid class list for the liquid
  "liquids": {"source_plate": "samples to replicate"},
}

# %% Deck
from pylabrobot.resources import (  # noqa: E402
  cor_96_wellplate_360uL_Fb,
  hamilton_96_tiprack_50uL_filter,
  hamilton_96_tiprack_300uL_filter,
  hamilton_96_tiprack_1000uL_filter,
)

from star_agent.deck import standard_deck  # noqa: E402

TIP_RACKS = {
  50: hamilton_96_tiprack_50uL_filter,
  300: hamilton_96_tiprack_300uL_filter,
  1000: hamilton_96_tiprack_1000uL_filter,
}


def build_deck(params):
  if not 1 <= params["num_copies"] <= 4:
    raise ValueError("num_copies must be 1-4 with this deck layout")
  deck = standard_deck(with_tips=False)
  racks_needed = params["num_copies"] if params["fresh_tips_per_plate"] else 1
  tip_carrier = deck.get_resource("tip_carrier_2")
  for i in range(racks_needed):
    tip_carrier[i] = TIP_RACKS[params["tip_volume"]](name=f"head96_tips_{i + 1}")

  src_carrier = deck.get_resource("plate_carrier_1")
  src_carrier[0] = source = cor_96_wellplate_360uL_Fb(name="source_plate")
  source.set_well_volumes([params["source_volume_per_well"]] * 96)

  dst_carrier = deck.get_resource("plate_carrier_2")
  for i in range(params["num_copies"]):
    dst_carrier[i] = cor_96_wellplate_360uL_Fb(name=f"copy_plate_{i + 1}")
  return deck


# %% Protocol
from pylabrobot.lib.liquid_handling.mix import Mix  # noqa: E402

from star_agent.helpers import full_rack  # noqa: E402
from star_agent.liquids import liquid_kwargs96  # noqa: E402


async def protocol(lh, params):
  source = lh.deck.get_resource("source_plate")
  racks = [r for r in lh.deck.get_all_resources() if r.name.startswith("head96_tips_")]
  copies = [lh.deck.get_resource(f"copy_plate_{i + 1}") for i in range(params["num_copies"])]
  v = params["volume"]
  mix = None
  if params["mix_cycles"]:
    mix = Mix(volume=params["mix_volume"], repetitions=params["mix_cycles"], flow_rate=50)

  async def finish_tips(rack):
    if params["discard_tips"]:
      await lh.discard_tips96()
    else:
      await lh.drop_tips96(rack)

  rack = full_rack(racks)
  await lh.pick_up_tips96(rack)
  kw = liquid_kwargs96(lh, params["liquid"], mode=params["dispense_mode"])
  for i, dest in enumerate(copies):
    if params["fresh_tips_per_plate"] and i > 0:
      await finish_tips(rack)
      rack = full_rack(racks)
      await lh.pick_up_tips96(rack)
    await lh.aspirate96(source, volume=v, **kw)
    await lh.dispense96(dest, volume=v, mix=mix, **kw)
  await finish_tips(rack)


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
