"""Serial dilution across a 96-well plate with the 8 channels.

Template protocol. Copy it to protocols/drafts/ and change PARAMS rather than editing it here.

What it does
  1. Fills columns 2..N of the plate with diluent from a trough (one set of tips).
  2. Column 1 already holds the top concentration (loaded by the operator).
  3. Transfers `transfer_volume` from column 1 -> 2 -> ... -> N, mixing after each dispense.
     By default one set of tips does the whole series (lesson L003): each row's tip only moves
     from higher to lower concentration. `fresh_tips_per_transfer: True` uses a new set of tips
     for every step instead - suggest it when the assay is sensitive to small concentration
     errors at the low end. The diluent fill in step 1 reuses one set of tips because they only
     touch clean diluent and dispense from above into empty wells - confirm this is acceptable
     with the user.
  4. Optionally removes `transfer_volume` from the last column so every well ends at the same
     volume (with the series tips, or a fresh set if `fresh_tips_per_transfer`).

Dilution factor per step = (transfer_volume + diluent_volume) / transfer_volume.

Status: template (simulation-verified by tests/test_templates.py)
"""

# %% [markdown]
# # Serial dilution
# Change the numbers in **Parameters**, then run the last cell. Nothing touches the robot unless
# you deliberately switch on hardware mode.

# %% Parameters
PARAMS = {
  "num_columns": 12,  # columns in the series, including column 1 (top concentration)
  "transfer_volume": 50.0,  # uL moved from each column to the next
  "diluent_volume": 100.0,  # uL of diluent pre-filled in columns 2..N
  "mix_cycles": 3,
  "mix_volume": 100.0,  # uL per mix stroke (keep below the tip size)
  "equalise_last_column": True,  # remove transfer_volume from the last column at the end
  "fresh_tips_per_transfer": False,  # False: one set of tips for the whole series (high -> low)
  "liquid": "DMSO",  # liquid class used for every step (ask the user)
  "dispense_mode": "surface_empty",  # dispense into liquid so mixing starts at the surface
  "tip_volume": 300,  # 50, 300 or 1000
  "trough_volume": 150_000.0,  # uL of diluent loaded in the trough
  "liquids": {  # shown on the operator checklist
    "dilution_plate": "column 1: compound at top concentration",
    "diluent_trough": "diluent (e.g. DMSO)",
  },
}

# %% Deck
from pylabrobot.resources import (  # noqa: E402
  cor_96_wellplate_360uL_Fb,
  hamilton_1_trough_200mL_Vb,
  hamilton_96_tiprack_50uL_filter,
  hamilton_96_tiprack_300uL_filter,
  hamilton_96_tiprack_1000uL_filter,
)

from star_agent.deck import DeckPlan  # noqa: E402
from star_agent.helpers import racks_needed  # noqa: E402

TIP_RACKS = {
  50: hamilton_96_tiprack_50uL_filter,
  300: hamilton_96_tiprack_300uL_filter,
  1000: hamilton_96_tiprack_1000uL_filter,
}


def tip_columns(params):
  """Columns of 8 tips the run uses: one for the diluent fill, then either one for the whole
  series (including equalising) or one per transfer step plus one to equalise."""
  if params["fresh_tips_per_transfer"]:
    return 1 + (params["num_columns"] - 1) + (1 if params["equalise_last_column"] else 0)
  return 2


def build_deck(params):
  plan = DeckPlan()
  for i in range(racks_needed(tip_columns(params) * 8)):
    plan.add(TIP_RACKS[params["tip_volume"]](name=f"dilution_tips_{i + 1}"), role="tips")
  trough = plan.add(hamilton_1_trough_200mL_Vb(name="diluent_trough"), role="source")
  trough.tracker.set_volume(params["trough_volume"])
  plate = plan.add(cor_96_wellplate_360uL_Fb(name="dilution_plate"), role="working")
  top = params["diluent_volume"] + params["transfer_volume"]
  for well in plate.get_items([f"{r}1" for r in "ABCDEFGH"]):
    well.tracker.set_volume(top)
  return plan.build()


# %% Protocol
from pylabrobot.lib.liquid_handling.mix import Mix  # noqa: E402

from star_agent.helpers import column, next_tips  # noqa: E402
from star_agent.liquids import liquid_kwargs  # noqa: E402

CHANNELS = list(range(8))


async def protocol(lh, params):
  plate = lh.deck.get_resource("dilution_plate")
  trough = lh.deck.get_resource("diluent_trough")
  tips = [lh.deck.get_resource(f"dilution_tips_{i + 1}")
          for i in range(racks_needed(tip_columns(params) * 8))]
  n = params["num_columns"]
  v_t, v_d = params["transfer_volume"], params["diluent_volume"]
  liquid, mode = params["liquid"], params["dispense_mode"]

  # 1. Diluent into columns 2..N (same tips throughout: diluent only).
  await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
  kw = liquid_kwargs(lh, liquid, CHANNELS, mode="jet_empty")
  for col in range(2, n + 1):
    await lh.aspirate([trough] * 8, vols=[v_d] * 8, use_channels=CHANNELS, **kw)
    await lh.dispense(column(plate, col), vols=[v_d] * 8, use_channels=CHANNELS, **kw)
  await lh.discard_tips()

  # 2. Transfer down the series, mixing after each dispense. One set of tips for the whole
  #    series (L003) unless fresh_tips_per_transfer.
  fresh = params["fresh_tips_per_transfer"]
  mix = Mix(volume=params["mix_volume"], repetitions=params["mix_cycles"], flow_rate=100)
  await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
  for col in range(1, n):
    if fresh and col > 1:
      await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
    kw = liquid_kwargs(lh, liquid, CHANNELS, mode=mode)
    await lh.aspirate(column(plate, col), vols=[v_t] * 8, use_channels=CHANNELS, **kw)
    await lh.dispense(column(plate, col + 1), vols=[v_t] * 8, use_channels=CHANNELS,
                      mix=[mix] * 8, **kw)
    if fresh:
      await lh.discard_tips()

  # 3. Equalise the last column.
  if params["equalise_last_column"]:
    if fresh:
      await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
    kw = liquid_kwargs(lh, liquid, CHANNELS, mode=mode)
    await lh.aspirate(column(plate, n), vols=[v_t] * 8, use_channels=CHANNELS, **kw)
    await lh.discard_tips()  # liquid goes to waste with the tips
  elif not fresh:
    await lh.discard_tips()


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
