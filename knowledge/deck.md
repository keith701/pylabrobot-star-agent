# Deck layout

There is **no fixed deck**. Carriers are loaded per run: each protocol lists what it needs, the
layout is generated automatically (`star_agent/deck.py`, `DeckPlan`), and the operator loads the
deck from the printable deck map (`outputs/<protocol>/deck_map.html`) and the checklist.

## How a protocol asks for labware

```python
from star_agent.deck import DeckPlan
plan = DeckPlan()
plan.add(hamilton_96_tiprack_300uL_filter(name="tips_1"), role="tips")
src = plan.add(cor_96_wellplate_360uL_Fb(name="source_plate"), role="source", head96=True)
src.set_well_volumes([100] * 96)
plan.add(cor_96_wellplate_360uL_Fb(name="assay_plate"), role="destination", head96=True)
deck = plan.build()
```

Roles: `tips`; `source` (plates, troughs and reservoirs liquid is taken from); `working` (filled
and taken from during the run, e.g. a dilution plate); `destination` (final plates).
`head96=True` on everything the 96 head touches.

To pin labware at particular positions on separate carriers, pass a shared `carrier_group` and a
1-based `position` to each `add` call. Each distinct group makes one carrier; unlisted positions
remain empty. For example, position 1 is the front and position 5 is the back on an L5 carrier.

## Layout rules (agreed with the lab, 2026-11-24)

1. Left to right by role: **tips -> sources -> working plates -> destinations**.
2. Each role gets its own carriers. Within a role, carriers appear in the order items were added,
   one carrier type at a time.
3. Carriers sit side by side from track 1, with no gaps.
4. Positions on a carrier fill from the **front** (position 1 = front-most).
5. The same protocol and parameters always give the same layout.
6. Anything the 96 head uses must be within its reach (A1 at x <= 974 mm, roughly the left 39
   tracks); the layout refuses otherwise.
7. The lab buys whatever carriers are needed; there is no stock limit.

## Carriers used

| Labware | Carrier (Hamilton part) | PyLabRobot | Width |
|---|---|---|---|
| Tip racks | TIP_CAR_480_A00 (5 positions) | `hamilton_tip_carrier_L5` | 6 tracks |
| SBS plates, plate-style reservoirs (e.g. 1-well 100 mL) | PLT_CAR_L5AC_A00 (5 positions) | `hamilton_plate_carrier_L5_ac` | 6 tracks |
| 200 mL troughs (`hamilton_1_trough_200mL_Vb`) | Trough_CAR_4R200_A00 (4 positions) | `Trough_CAR_4R200_A00` | 2 tracks |
| Anything else (tube racks, 60/120 mL troughs, ...) | not mapped yet: `add-labware` skill, part B | | |

The deck also has built-in waste: `trash` (8 channels) and `trash_core96` (96 head).

## Deck map

`deck_map.html` (written with every simulation) shows each carrier as a column in track order,
with the track its left edge goes on, the Hamilton part name, and every position colour-coded by
role (grey tips, blue sources, amber working, green destinations) with what to load. Widths are
not to scale; front-to-back positions are. A table on the second printed page lists the same.
