# PyLabRobot API notes for this STAR (verified)

Verified against **PyLabRobot 1.0.0b1, commit 705a812** (see `star_agent/config.py`) by running
the templates in simulation. Calls listed here are known to work; anything else, check in the
installed source (`python -c "import pylabrobot, os; print(os.path.dirname(pylabrobot.__file__))"`)
before using it, and add it here once verified.

## Which API

PyLabRobot 1.0 ships two STAR APIs. **We use the mature one**:

```python
from pylabrobot.legacy.liquid_handling import LiquidHandler          # yes
from pylabrobot.legacy.liquid_handling.backends.hamilton.STAR_backend import STARBackend  # hardware only
```

Not `pylabrobot.hamilton.star.STAR(...)` / `star.pipettes` / `star.head96` (the new v1 API). It is
beta and behaves differently (e.g. it rejected a valid first 20 uL 96-head dispense). The team
chose the mature API on 2026-11-24. `pylabrobot.liquid_handling` (without `.legacy`) still works
but warns that it is deprecated.

You never create the backend in a protocol: `star_agent.runtime` does (chatterbox for simulation,
`STARBackend()` only for an operator-confirmed hardware run).

## Resources

```python
from pylabrobot.resources import (
  hamilton_tip_carrier_L5, hamilton_plate_carrier_L5_ac, Trough_CAR_4R200_A00,
  hamilton_96_tiprack_50uL_filter, hamilton_96_tiprack_300uL_filter, hamilton_96_tiprack_1000uL_filter,
  hamilton_96_tiprack_50uL, hamilton_96_tiprack_300uL, hamilton_96_tiprack_1000uL,  # non-filter
  cor_96_wellplate_360uL_Fb, hamilton_1_trough_200mL_Vb, agenbio_1_troughplate_100mL_Fl,
  Greiner_384_wellplate_28ul_Fb,
)
# Protocols don't place carriers themselves: star_agent.deck.DeckPlan does (knowledge/deck.md).
# Underneath it uses:
carrier[0] = plate                                   # carrier site [0] = FRONT position
deck.assign_child_resource(carrier, track=13)        # `track=` (not the deprecated `rails=`)
```

- Use the **lowercase** names. `Cor_96_wellplate_360ul_Fb`, `TIP_CAR_480_A00`, `PLT_CAR_L5AC_A00`
  are deprecated aliases. List what exists with
  `python -c "import pylabrobot.resources as r; print([n for n in dir(r) if 'wellplate' in n])"`.
- Carrier position index 0 is the **front** of the carrier (lowest y). The checklist numbers
  positions 1..5 from the front.
- `hamilton_96_tiprack_*` nominal 300 uL filter tips report `maximal_volume` 360; 1000 -> 1065;
  50 -> 60. `star_agent.liquids` maps these back.
- An L5 carrier is 6 tracks wide; `Trough_CAR_4R200_A00` is 2 tracks wide. The STAR deck has
  54 tracks.
- Deck has `trash` (8 channels) and `trash_core96` (96 head) built in.

## Starting volumes and tracking

`star_agent.runtime` turns on tip and volume tracking and `Strictness.STRICT` (unknown keyword
arguments raise instead of being ignored).

```python
plate.set_well_volumes([100] * 96)                  # all wells
plate.get_well("A1").tracker.set_volume(150)        # one well
trough.tracker.set_volume(150_000)
rack = hamilton_96_tiprack_300uL_filter(name="t", with_tips=False)  # empty rack
```

Errors you will see and what they mean: `TooLittleLiquidError` (aspirating more than the well
holds, or dispensing more than the tip holds), `TooLittleVolumeError` (well or tip would
overflow), `NoTipError` / `HasTipError` (tip state wrong), `ValueError: Container too small to
accommodate 96 head`.

## 8 independent channels

```python
from star_agent.helpers import next_tips, column
from star_agent.liquids import liquid_kwargs
ch = list(range(8))
await lh.pick_up_tips(next_tips([rack1, rack2]), use_channels=ch)    # next full column
kw = liquid_kwargs(lh, "DMSO", ch, mode="jet_empty")                  # AFTER pick-up
await lh.aspirate(column(plate, 1), vols=[50] * 8, use_channels=ch, **kw)
await lh.dispense(column(plate, 2), vols=[50] * 8, use_channels=ch, mix=[mix] * 8, **kw)
await lh.aspirate([trough] * 8, vols=[100] * 8, use_channels=ch, **kw)   # 8 channels in one trough
await lh.discard_tips()        # to trash (liquid in the tips goes with them)
await lh.return_tips()         # back where they came from
```

- Per-channel volumes are fine: `vols=[12.5, 30.0, ...]`.
- Fewer than 8 channels: `use_channels=[0, 1, 2]` and lists of the same length.
- Mix: `from pylabrobot.lib.liquid_handling.mix import Mix`;
  `Mix(volume=80, repetitions=3, flow_rate=100)`, passed as `mix=[...]` (one per channel) on
  `aspirate` (before drawing) or `dispense` (after dispensing).
- Channel 0 is the back-most channel; `column(plate, n)` returns wells A..H (back to front),
  matching channels 0..7.

## CoRe 96 head

```python
from star_agent.liquids import liquid_kwargs96
await lh.pick_up_tips96(rack)                 # needs a full rack
kw = liquid_kwargs96(lh, "water", mode="jet_empty")
await lh.aspirate96(source_plate, volume=20, **kw)
await lh.dispense96(dest_plate, volume=20, mix=Mix(...), **kw)   # mix is a single Mix here
await lh.dispense96(plate384.get_quadrant("top_left", quadrant_type="checkerboard"), volume=5, **kw)
await lh.discard_tips96()        # or: await lh.drop_tips96(rack)
```

- **The 96 head does not fit into `hamilton_1_trough_200mL_Vb`** ("Container too small to
  accommodate 96 head"). For a reagent reservoir use an SBS-footprint single-well plate such as
  `agenbio_1_troughplate_100mL_Fl` on a **plate carrier**, and aspirate from `reservoir.get_item(0)`.
- **`aspirate96` from a plate takes from all 96 wells, so every well must hold at least the
  volume** - an empty well fails with `TooLittleLiquidError: ... > 0uL`. If only some columns
  have liquid (e.g. a dilution series in columns 1-10), ask the user what goes in the other
  wells (vehicle/DMSO controls, buffer) or use the 8 channels for those columns instead.
- 384 quadrants: `get_quadrant("top_left" | "top_right" | "bottom_left" | "bottom_right",
  quadrant_type="checkerboard")` -> A1/A2/B1/B2 interleaved quadrants.

## Liquid classes

The STAR backend uses the **water** class unless told otherwise. Always go through
`star_agent.liquids` (`liquid_kwargs` / `liquid_kwargs96`), using the same liquid and mode for an
aspirate and its dispense. Not every combination exists - see `knowledge/liquid_handling.md` or
run `python -m star_agent.liquids` for the full table. `NoLiquidClassError` explains alternatives.

## Visualiser

`python <protocol>.py --visualize` (or `VISUALIZE = True` in the notebook) opens the PLR
visualiser in the browser and slows each step down (`--step-delay`).
