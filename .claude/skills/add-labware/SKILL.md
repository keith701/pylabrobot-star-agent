---
name: add-labware
description: Add labware that is not in PyLabRobot's library (plates, tube racks, troughs), teach the automatic deck layout which carrier a new kind of labware goes on, or change the layout rules. Use when a protocol needs labware or a carrier the agent doesn't know, or someone asks how the deck is laid out.
---

# Labware, carriers and deck layout

Background: there is no fixed deck. Each protocol lists what it needs with a role
(`DeckPlan.add(..., role="tips" | "source" | "working" | "destination")`) and
`star_agent/deck.py` places carriers and labware automatically; the operator loads the deck from
the printable `outputs/<protocol>/deck_map.html`. The rules are in `knowledge/deck.md`.

## A. Labware not in PyLabRobot

Read `star_agent/labware/README.md`. First check it isn't already in the library:
`python -m star_agent.labware <search term>` (try the maker, well count, volume).

For each new item, ask for (and record where each number comes from: datasheet link, VENUS
labware file, or callipers - who and when):
- Product name / catalogue number.
- Footprint: size x/y/z in mm.
- Grid: columns x rows; centre of A1 from the plate's left edge and from its back (row A) edge;
  centre-to-centre pitch.
- Wells: round or square, inside size at the top, well height, height of the well underside above
  the plate base, floor thickness, bottom type (flat/U/V), max volume.
- For tube racks, troughs and other shapes: inner dimensions and max volume; base the definition
  on the closest item in `pylabrobot.resources`.

If the user doesn't know a z value, compare with the most similar PyLabRobot plate and say which
values you borrowed - z errors are the dangerous ones (tips crashing or aspirating air).

Copy `star_agent/labware/_template.py` to `star_agent/labware/<model>.py` (function, file and
`model=` share the name), using `make_plate` for plates. Keep `verified=False`. Then:
- `python -m star_agent.labware` - it must be listed.
- `python -m pytest -q` - every labware file is built and used in a simulated transfer.

Tell the user it stays "unverified" (the checklist and deck map warn; hardware runs need
`--accept-unverified-labware`) until someone checks it carefully on the real STAR; then set
`verified=True` and record a lesson saying who checked it and how. Offer to commit.

## B. A new kind of carrier

`carrier_for()` in `star_agent/deck.py` picks the carrier: tip racks -> TIP_CAR_480_A00,
SBS-footprint plates and plate-style reservoirs -> PLT_CAR_L5AC_A00, 200 mL troughs ->
Trough_CAR_4R200_A00. Anything else (tube racks, 60/120 mL troughs, special carriers) raises
`LayoutError`. To support it:
1. Ask the user which Hamilton carrier they use (part name/number). Look for it in
   `pylabrobot.resources` (`python -m star_agent.labware CAR`); if it isn't there it has to be
   defined like Part A, but as a `Carrier` - ask for its dimensions and site positions.
2. Add the mapping (`TROUGH_CARRIERS`, or a new branch in `carrier_for`), its Hamilton part name
   in `HAMILTON_PART` and a label in `CARRIER_LABEL`.
3. Add a test in `tests/test_deck_layout.py`, run `python -m pytest -q`, offer to commit.

A protocol can also pass `carrier=<factory>` to `DeckPlan.add` for a one-off.

## C. Changing the layout rules

The rules (left to right: tips -> sources -> working -> destinations; separate carriers per role;
no gaps; positions fill from the front; 96-head reach check) were agreed with the lab. Change
them only when a user asks: update the docstring in `star_agent/deck.py` and `knowledge/deck.md`,
record a lesson, and re-run the tests (every template must still simulate).
