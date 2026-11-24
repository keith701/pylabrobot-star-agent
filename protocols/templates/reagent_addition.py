"""Add one reagent from a trough to every well of one or more 96-well plates.

Template protocol. Copy it to protocols/drafts/ and change PARAMS rather than editing it here.

What it does
  With the 96 head (default): one full rack of tips; for each plate, aspirate `volume` per
  channel from a plate-footprint single-well reservoir and dispense into all 96 wells. (The 96
  head does not fit into a 200 mL trough on a trough carrier: it needs an SBS-footprint
  reservoir on a plate carrier.)
  With the 8 channels (`use_96_head: False`): column by column, only the columns listed.
  Tips are reused because they only touch the reagent; dispense is from above (jet) so they never
  touch the liquid already in the wells. Use a surface dispense + fresh tips if the wells must be
  touched.

Status: template (simulation-verified by tests/test_templates.py)
"""

# %% [markdown]
# # Reagent addition

# %% Parameters
PARAMS = {
  "num_plates": 2,  # 1-5 (plate_carrier_1 positions 1-5)
  "volume": 25.0,  # uL of reagent per well
  "use_96_head": True,
  "columns": list(range(1, 13)),  # only used with the 8 channels
  "existing_volume_per_well": 50.0,  # uL already in each well (for capacity checks)
  "reagent_trough_volume": 50_000.0,  # uL loaded in the trough / reservoir
  "liquid": "water",
  "dispense_mode": "jet_empty",
  "tip_volume": 300,
  "liquids": {"reagent_trough": "reagent", "assay_plate_1": "samples", "assay_plate_2": "samples"},
}

# %% Deck
from pylabrobot.resources import (  # noqa: E402
  cor_96_wellplate_360uL_Fb,
  agenbio_1_troughplate_100mL_Fl,
  hamilton_1_trough_200mL_Vb,
  hamilton_96_tiprack_50uL_filter,
  hamilton_96_tiprack_300uL_filter,
  hamilton_96_tiprack_1000uL_filter,
)

from star_agent.deck import DeckPlan  # noqa: E402

TIP_RACKS = {
  50: hamilton_96_tiprack_50uL_filter,
  300: hamilton_96_tiprack_300uL_filter,
  1000: hamilton_96_tiprack_1000uL_filter,
}


def build_deck(params):
  if params["num_plates"] < 1:
    raise ValueError("num_plates must be at least 1")
  plan = DeckPlan()
  head96 = params["use_96_head"]
  plan.add(TIP_RACKS[params["tip_volume"]](name="reagent_tips"), role="tips", head96=head96)
  if head96:
    # SBS-footprint 1-well reservoir (goes on a plate carrier), so all 96 tips fit.
    reservoir = plan.add(agenbio_1_troughplate_100mL_Fl(name="reagent_trough"), role="source",
                         head96=True)
    reservoir.get_item(0).tracker.set_volume(params["reagent_trough_volume"])
  else:
    trough = plan.add(hamilton_1_trough_200mL_Vb(name="reagent_trough"), role="source")
    trough.tracker.set_volume(params["reagent_trough_volume"])
  for i in range(params["num_plates"]):
    plate = plan.add(cor_96_wellplate_360uL_Fb(name=f"assay_plate_{i + 1}"), role="destination",
                     head96=head96)
    plate.set_well_volumes([params["existing_volume_per_well"]] * 96)
  return plan.build()


# %% Protocol
from star_agent.helpers import column, next_tips  # noqa: E402
from star_agent.liquids import liquid_kwargs, liquid_kwargs96  # noqa: E402

CHANNELS = list(range(8))


async def protocol(lh, params):
  trough = lh.deck.get_resource("reagent_trough")
  if params["use_96_head"]:
    trough = trough.get_item(0)  # the single well of the reservoir plate
  tips = lh.deck.get_resource("reagent_tips")
  plates = [lh.deck.get_resource(f"assay_plate_{i + 1}") for i in range(params["num_plates"])]
  v, liquid, mode = params["volume"], params["liquid"], params["dispense_mode"]

  if params["use_96_head"]:
    await lh.pick_up_tips96(tips)
    kw = liquid_kwargs96(lh, liquid, mode=mode)
    for plate in plates:
      await lh.aspirate96(trough, volume=v, **kw)
      await lh.dispense96(plate, volume=v, **kw)
    await lh.discard_tips96()
    return

  await lh.pick_up_tips(next_tips([tips]), use_channels=CHANNELS)
  kw = liquid_kwargs(lh, liquid, CHANNELS, mode=mode)
  for plate in plates:
    for col in params["columns"]:
      await lh.aspirate([trough] * 8, vols=[v] * 8, use_channels=CHANNELS, **kw)
      await lh.dispense(column(plate, col), vols=[v] * 8, use_channels=CHANNELS, **kw)
  await lh.discard_tips()


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
