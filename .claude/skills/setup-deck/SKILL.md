---
name: setup-deck
description: Replace the placeholder STAR deck layout with the real one, and define custom labware (plates, tubes, troughs not in PyLabRobot). Use when someone wants to describe their deck, add labware, or when the deck is still a placeholder.
---

# Set up the real deck and custom labware

## Part A: the deck layout

1. Explain why: the simulation and checklists are only as good as the deck model.
2. Ask the user to describe the deck from left to right, one carrier at a time (offer to accept a
   photo of the deck or a VENUS deck layout screenshot as a starting point). For each carrier:
   - Carrier type: Hamilton name or part number (e.g. PLT_CAR_L5AC_A00, TIP_CAR_480_A00).
     Find the PyLabRobot equivalent in `pylabrobot.resources` (lowercase names, e.g.
     `hamilton_plate_carrier_L5_ac`); if there isn't one, it's custom labware (Part B).
   - Track number of its left edge (as shown on the deck / in VENUS).
   - What normally sits in each position (tip rack type, plate type, trough), or "varies".
   - Ask how VENUS numbers carrier positions for them (front or back = 1) and record the answer
     in `knowledge/hardware.md`; checklists number from the front.
3. Show the whole layout back as a table and get confirmation.
4. Update `star_agent/deck.py`: keep the `standard_deck()` signature and existing carrier names
   where the role is the same (templates use `tip_carrier_2`, `plate_carrier_1`,
   `plate_carrier_2`, `trough_carrier_1`); if names must change, update the templates too. Set
   `IS_PLACEHOLDER = False` only when the user confirms the layout is the real one.
5. Update `knowledge/deck.md` to match (remove the placeholder warning only when it's real).
6. Run `python -m pytest -q`. Templates that no longer fit the deck: fix them, or tell the user.
7. Offer to commit.

## Part B: custom labware

For each item, ask for (and say where each number comes from: datasheet, callipers, VENUS
.rck/.ctr file):
- Footprint: size x/y/z in mm.
- Grid: rows x columns, A1 position offset from the front-left corner (dx, dy), well spacing
  (item_dx, item_dy), well bottom height above the base (dz).
- Wells: shape (round/square), top size, depth, bottom type (flat/U/V), max volume.
- For tubes/troughs: inner dimensions and max volume.

Write a factory function in `star_agent/labware.py` (see the commented template there) and
register it in `CUSTOM_LABWARE` with `verified=False` and the `source`. Check it builds and
works: simulate a short transfer into it. Tell the user it stays "unverified" (the checklist warns,
hardware runs need `--accept-unverified-labware`) until someone checks it on the real STAR (e.g.
a slow, careful test with teaching or a dry run); then set `verified=True` and record a lesson.
