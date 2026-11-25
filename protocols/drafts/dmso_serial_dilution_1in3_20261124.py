"""12-point 1:3 serial dilution in DMSO, starting from 5 uL of 20 mM stock in column 1.

What it does (8 channels, all 8 rows A-H, one compound per row)
  1. Adds 95 uL DMSO to column 1 (5 uL of 20 mM stock -> 100 uL of 1 mM) and 60 uL DMSO to
     columns 2-12, from the trough. One set of tips for the whole fill: they only touch clean
     DMSO and dispense from above the wells without touching the liquid.
  2. Picks up a new set of tips. Column 1 -> 2: mix column 1 (3 x 50 uL) to mix in the diluent,
     take 30 uL, dispense into column 2 and mix (3 x 50 uL).
  3. Columns 2 -> 3 ... 11 -> 12 with the same tips: take 30 uL, dispense into the next column
     and mix (3 x 50 uL). The tips only ever move from higher to lower concentration within
     each row. Set "fresh_tips_per_transfer" to True for a new set of tips at every step.
  4. Removes 30 uL from column 12 (to waste with the tips) so columns 2-12 all end at 60 uL.

Concentrations: column 1 = 1 mM, each column 1/3 of the one before, column 12 = about 5.6 nM.
Final volumes: column 1 = 70 uL, columns 2-12 = 60 uL.
All pipetting uses the DMSO liquid class.

Status: draft
"""

# %% [markdown]
# # 12-point 1:3 serial dilution in DMSO
# Change the numbers in **Parameters**, then run the last cell. Nothing touches the robot unless
# you deliberately switch on hardware mode.

# %% Parameters
PARAMS = {
  "num_columns": 12,  # points in the series, including column 1 (top concentration)
  "stock_volume": 5.0,  # uL of stock already in column 1 (loaded by the operator)
  "stock_conc_mM": 20.0,  # mM, concentration of the stock in column 1
  "top_conc_mM": 1.0,  # mM, wanted concentration in column 1 after adding DMSO
  "transfer_volume": 30.0,  # uL moved from each column to the next
  "diluent_volume": 60.0,  # uL of DMSO pre-filled in columns 2..12 (30 + 60 = 1:3)
  "mix_cycles": 3,  # mix strokes after each dispense (and in column 1 before the first take)
  "mix_volume": 50.0,  # uL per mix stroke
  "mix_flow_rate": 100.0,  # uL/s
  "equalise_last_column": True,  # remove transfer_volume from column 12 at the end
  "fresh_tips_per_transfer": False,  # False: one set of tips for the whole series (high -> low)
  "liquid": "DMSO",  # liquid class for every step (stock and diluent are both DMSO)
  "dispense_mode": "surface_empty",  # transfers dispense at the liquid surface before mixing
  "tip_volume": 300,  # uL, filter tips
  "trough_volume": 20_000.0,  # uL of DMSO loaded in the trough
  "liquids": {  # shown on the operator checklist
    "dilution_plate": "Corning 3788: column 1, rows A-H: 5 uL of 20 mM compound stock in DMSO; "
                      "columns 2-12 empty",
    "diluent_trough": "DMSO, 20 mL",
  },
}

# %% Deck
from pylabrobot.resources import hamilton_1_trough_200mL_Vb, hamilton_96_tiprack_300uL_filter  # noqa: E402

from star_agent.deck import DeckPlan  # noqa: E402
from star_agent.helpers import racks_needed  # noqa: E402
from star_agent.labware import cor_96_wellplate_360uL_Ub  # noqa: E402

ROWS = "ABCDEFGH"


def plan(params):
  """Check the numbers make sense and return the derived volumes. Raises ValueError if not."""
  n = params["num_columns"]
  if not 2 <= n <= 12:
    raise ValueError("num_columns must be between 2 and 12 (a 96-well plate has 12 columns).")
  if params["tip_volume"] != 300:
    raise ValueError("This protocol is set up for 300 uL filter tips.")
  top_total = params["stock_volume"] * params["stock_conc_mM"] / params["top_conc_mM"]
  top_diluent = top_total - params["stock_volume"]
  if top_diluent <= 0:
    raise ValueError("The top concentration must be lower than the stock concentration.")
  v_t, v_d = params["transfer_volume"], params["diluent_volume"]
  if v_t > top_total:
    raise ValueError(f"Can't take {v_t} uL from column 1: it only holds {top_total:g} uL.")
  if params["mix_volume"] > min(top_total, v_t + v_d) * 0.9:
    raise ValueError("mix_volume must stay below about 90% of the liquid in the well.")
  if max(top_diluent, v_d, params["mix_volume"]) > 0.8 * params["tip_volume"]:
    raise ValueError("A volume is too large for the tips.")
  # tip columns: 1 for the fill, then either 1 for the whole series (incl. equalising) or
  # (n - 1) transfers + 1 equalise
  if params["fresh_tips_per_transfer"]:
    tip_columns = 1 + (n - 1) + (1 if params["equalise_last_column"] else 0)
  else:
    tip_columns = 2
  return {"top_total": top_total, "top_diluent": top_diluent, "tip_columns": tip_columns,
          "dilution_factor": (v_t + v_d) / v_t}


def build_deck(params):
  p = plan(params)
  deck_plan = DeckPlan()
  for i in range(racks_needed(p["tip_columns"] * 8)):
    deck_plan.add(hamilton_96_tiprack_300uL_filter(name=f"dilution_tips_{i + 1}"), role="tips")
  trough = deck_plan.add(hamilton_1_trough_200mL_Vb(name="diluent_trough"), role="source")
  trough.tracker.set_volume(params["trough_volume"])
  plate = deck_plan.add(cor_96_wellplate_360uL_Ub(name="dilution_plate"), role="working")
  for well in plate.get_items([f"{r}1" for r in ROWS]):
    well.tracker.set_volume(params["stock_volume"])
  return deck_plan.build()


# %% Protocol
from pylabrobot.lib.liquid_handling.mix import Mix  # noqa: E402

from star_agent.helpers import column, next_tips  # noqa: E402
from star_agent.liquids import liquid_kwargs  # noqa: E402

CHANNELS = list(range(8))


async def protocol(lh, params):
  p = plan(params)
  plate = lh.deck.get_resource("dilution_plate")
  trough = lh.deck.get_resource("diluent_trough")
  n_racks = racks_needed(p["tip_columns"] * 8)
  tips = [lh.deck.get_resource(f"dilution_tips_{i + 1}") for i in range(n_racks)]
  n = params["num_columns"]
  v_t, v_d = params["transfer_volume"], params["diluent_volume"]
  liquid, mode = params["liquid"], params["dispense_mode"]
  mix = Mix(volume=params["mix_volume"], repetitions=params["mix_cycles"],
            flow_rate=params["mix_flow_rate"])

  # 1. DMSO into column 1 (to reach the top concentration) and columns 2..n. One set of tips,
  #    dispensed from above (jet) so the tips never touch the compound.
  await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
  kw = liquid_kwargs(lh, liquid, CHANNELS, mode="jet_empty")
  for col, vol in [(1, p["top_diluent"])] + [(c, v_d) for c in range(2, n + 1)]:
    await lh.aspirate([trough] * 8, vols=[vol] * 8, use_channels=CHANNELS, **kw)
    await lh.dispense(column(plate, col), vols=[vol] * 8, use_channels=CHANNELS, **kw)
  await lh.discard_tips()

  # 2-3. Transfer down the series. Column 1 is mixed before the first take (the diluent was only
  #      added on top of the stock); every dispense is mixed after. By default one set of tips
  #      does the whole series: each row's tip only moves from higher to lower concentration.
  fresh = params["fresh_tips_per_transfer"]
  await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
  for col in range(1, n):
    if fresh and col > 1:
      await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
    kw = liquid_kwargs(lh, liquid, CHANNELS, mode=mode)
    asp_mix = {"mix": [mix] * 8} if col == 1 else {}
    await lh.aspirate(column(plate, col), vols=[v_t] * 8, use_channels=CHANNELS, **asp_mix, **kw)
    await lh.dispense(column(plate, col + 1), vols=[v_t] * 8, use_channels=CHANNELS,
                      mix=[mix] * 8, **kw)
    if fresh:
      await lh.discard_tips()

  # 4. Equalise the last column: take transfer_volume to waste with the tips.
  if params["equalise_last_column"]:
    if fresh:
      await lh.pick_up_tips(next_tips(tips), use_channels=CHANNELS)
    kw = liquid_kwargs(lh, liquid, CHANNELS, mode=mode)
    await lh.aspirate(column(plate, n), vols=[v_t] * 8, use_channels=CHANNELS, **kw)
    await lh.discard_tips()
  elif not fresh:
    await lh.discard_tips()


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
