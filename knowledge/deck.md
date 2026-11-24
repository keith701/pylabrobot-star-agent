# Standard deck layout

> **PLACEHOLDER.** This is not the real deck yet. Use the `setup-deck` skill to replace it.
> Until then, every checklist warns the operator, and hardware runs are refused unless the
> operator confirms they checked every position by hand.

Defined in `star_agent/deck.py` (`standard_deck()`). Positions count from the **front** of the
carrier (1 = front-most).

| Track | Carrier | Positions |
|---|---|---|
| 1 | `tip_carrier_1` (hamilton_tip_carrier_L5) | 1: 50 uL filter tips, 2: 300 uL filter, 3: 1000 uL filter, 4-5 free |
| 7 | `tip_carrier_2` (hamilton_tip_carrier_L5) | all free (protocol-specific racks, e.g. 96 head) |
| 13 | `plate_carrier_1` (hamilton_plate_carrier_L5_ac) | 5 plate positions |
| 19 | `plate_carrier_2` (hamilton_plate_carrier_L5_ac) | 5 plate positions |
| 25 | `trough_carrier_1` (Trough_CAR_4R200_A00) | 4 x 200 mL troughs |
| built in | `trash` (8 channels), `trash_core96` (96 head), `waste_block` | |

## What the agent needs to replace it

For each carrier on the real deck: the carrier type (Hamilton part name or catalogue number,
e.g. PLT_CAR_L5AC_A00), the track its left edge sits on, and what normally sits in each position.
Plus: any labware not in PyLabRobot's library (see `star_agent/labware/README.md`).
