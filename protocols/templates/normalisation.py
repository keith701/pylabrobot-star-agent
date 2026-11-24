"""Normalise sample concentrations into a new plate from a CSV worklist, with the 8 channels.

Template protocol. Copy it to protocols/drafts/ and change PARAMS rather than editing it here.

Worklist CSV columns: `well,concentration` (any concentration unit, as long as
`target_concentration` uses the same one). One row per sample well in the source plate.

For each sample:   sample volume  = target_concentration * final_volume / concentration
                   diluent volume = final_volume - sample volume
Samples already below the target concentration cannot be normalised: they are listed in the
report and skipped (nothing is transferred for them). Volumes below `min_transfer_volume` stop the
protocol before anything runs, so the user can pre-dilute or change the target.

What it does
  1. Diluent into each destination well (per-well volumes, one set of tips, from above).
  2. Sample from each source well into the same destination well (fresh tips for every column,
     surface dispense and mix).

Status: template (simulation-verified by tests/test_templates.py)
"""

# %% [markdown]
# # Normalisation from a worklist

# %% Parameters
PARAMS = {
  "worklist": "protocols/templates/data/normalisation_example.csv",  # relative to the repo root
  "target_concentration": 10.0,  # same unit as the worklist
  "final_volume": 50.0,  # uL in each destination well
  "min_transfer_volume": 1.0,  # uL; smaller transfers are refused (inaccurate)
  "source_volume_per_well": 60.0,  # uL in each source well at the start
  "mix_cycles": 3,
  "liquid": "water",  # samples and diluent (ask the user)
  "tip_volume": 50,
  "diluent_trough_volume": 50_000.0,
  "liquids": {
    "sample_plate": "samples (concentrations as in the worklist)",
    "diluent_trough": "diluent / buffer",
  },
}

# %% Worklist
import csv  # noqa: E402
from pathlib import Path  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]


def plan(params):
  """Return (transfers, skipped). transfers: list of (well, sample_uL, diluent_uL)."""
  path = Path(params["worklist"])
  if not path.is_absolute():
    path = REPO_ROOT / path
  with path.open(newline="", encoding="utf-8-sig") as f:
    rows = [(r["well"].strip().upper(), float(r["concentration"])) for r in csv.DictReader(f)]
  target, final = params["target_concentration"], params["final_volume"]
  transfers, skipped, too_small = [], [], []
  for well, conc in rows:
    if conc < target:
      skipped.append((well, conc))
      continue
    sample = round(target * final / conc, 2)
    diluent = round(final - sample, 2)
    for v in (sample, diluent):
      if 0 < v < params["min_transfer_volume"]:
        too_small.append((well, v))
    transfers.append((well, sample, diluent))
  short = [(w, s_) for w, s_, _ in transfers if s_ > params["source_volume_per_well"]]
  if short:
    raise ValueError(
      f"These samples need more than the {params['source_volume_per_well']} uL in the source "
      f"well: {short}. Load more sample, or lower final_volume / target_concentration."
    )
  if too_small:
    raise ValueError(
      f"Transfers below {params['min_transfer_volume']} uL: {too_small}. Pre-dilute these samples "
      "or change target_concentration / final_volume."
    )
  return transfers, skipped


# %% Deck
from pylabrobot.resources import (  # noqa: E402
  cor_96_wellplate_360uL_Fb,
  hamilton_1_trough_200mL_Vb,
  hamilton_96_tiprack_50uL_filter,
  hamilton_96_tiprack_300uL_filter,
)

from star_agent.deck import DeckPlan  # noqa: E402
from star_agent.helpers import racks_needed  # noqa: E402

TIP_RACKS = {50: hamilton_96_tiprack_50uL_filter, 300: hamilton_96_tiprack_300uL_filter}


def build_deck(params):
  transfers, _ = plan(params)
  deck_plan = DeckPlan()
  n_columns = 1 + len({w[1:] for w, s, _ in transfers if s > 0})  # diluent set + one per column
  for i in range(racks_needed(n_columns * 8)):
    deck_plan.add(TIP_RACKS[params["tip_volume"]](name=f"norm_tips_{i + 1}"), role="tips")
  source = deck_plan.add(cor_96_wellplate_360uL_Fb(name="sample_plate"), role="source")
  for well, _, _ in transfers:
    source.get_well(well).tracker.set_volume(params["source_volume_per_well"])
  trough = deck_plan.add(hamilton_1_trough_200mL_Vb(name="diluent_trough"), role="source")
  trough.tracker.set_volume(params["diluent_trough_volume"])
  deck_plan.add(cor_96_wellplate_360uL_Fb(name="normalised_plate"), role="destination")
  return deck_plan.build()


# %% Protocol
import logging  # noqa: E402

from pylabrobot.lib.liquid_handling.mix import Mix  # noqa: E402

from star_agent.helpers import next_tips  # noqa: E402
from star_agent.liquids import liquid_kwargs  # noqa: E402

log = logging.getLogger("pylabrobot.protocol")


def _by_column(transfers):
  cols = {}
  for t in transfers:
    cols.setdefault(int(t[0][1:]), []).append(t)
  return [cols[c] for c in sorted(cols)]


async def protocol(lh, params):
  transfers, skipped = plan(params)
  for well, conc in skipped:
    log.warning("Skipped %s: concentration %s is below the target %s", well, conc,
                params["target_concentration"])
  source = lh.deck.get_resource("sample_plate")
  dest = lh.deck.get_resource("normalised_plate")
  trough = lh.deck.get_resource("diluent_trough")
  tips = [lh.deck.get_resource(f"norm_tips_{i + 1}") for i in range(2)]
  liquid = params["liquid"]

  # 1. Diluent, column by column, same tips, from above (jet) so tips stay clean.
  await lh.pick_up_tips(next_tips(tips), use_channels=list(range(8)))
  for col in _by_column([t for t in transfers if t[2] > 0]):
    ch = list(range(len(col)))
    kw = liquid_kwargs(lh, liquid, ch, mode="jet_empty")
    vols = [t[2] for t in col]
    await lh.aspirate([trough] * len(col), vols=vols, use_channels=ch, **kw)
    await lh.dispense([dest.get_well(t[0]) for t in col], vols=vols, use_channels=ch, **kw)
  await lh.discard_tips()

  # 2. Samples, fresh tips per column, surface dispense + mix.
  for col in _by_column([t for t in transfers if t[1] > 0]):
    ch = list(range(len(col)))
    await lh.pick_up_tips(next_tips(tips, n=len(col)), use_channels=ch)
    kw = liquid_kwargs(lh, liquid, ch, mode="surface_empty")
    vols = [t[1] for t in col]
    mix_v = min(0.8 * params["final_volume"], 0.8 * params["tip_volume"])
    mix = [Mix(volume=mix_v, repetitions=params["mix_cycles"], flow_rate=50)] * len(col)
    await lh.aspirate([source.get_well(t[0]) for t in col], vols=vols, use_channels=ch, **kw)
    await lh.dispense([dest.get_well(t[0]) for t in col], vols=vols, use_channels=ch,
                      mix=mix if params["mix_cycles"] else None, **kw)
    await lh.discard_tips()


# %% Run
if __name__ == "__main__":
  from star_agent.runtime import run_cli

  run_cli(build_deck, protocol, PARAMS, __file__)
