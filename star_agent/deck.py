"""The lab's standard STAR deck layout.

!!! PLACEHOLDER LAYOUT !!!
This is NOT the real deck yet. It is a sensible default so protocols can be written and simulated
now. Replace it using the `setup-deck` skill, which asks for the real carriers, tracks and labware,
then updates this file and knowledge/deck.md. Until then, every hand-off checklist warns the
operator that the deck positions must be checked against the real instrument.

Protocols call `standard_deck()` and then put labware into the free carrier positions they need,
e.g.:

    deck = standard_deck()
    plate_carrier = deck.get_resource("plate_carrier_1")
    plate_carrier[0] = src = cor_96_wellplate_360uL_Fb(name="source_plate")
"""

from __future__ import annotations

from pylabrobot.resources import (
  STARDeck,
  Trough_CAR_4R200_A00,
  hamilton_96_tiprack_50uL_filter,
  hamilton_96_tiprack_300uL_filter,
  hamilton_96_tiprack_1000uL_filter,
  hamilton_plate_carrier_L5_ac,
  hamilton_tip_carrier_L5,
)

IS_PLACEHOLDER = True

# Track numbers (left edge of each carrier). A L5 carrier is 6 tracks wide.
TRACKS = {
  "tip_carrier_1": 1,
  "tip_carrier_2": 7,
  "plate_carrier_1": 13,
  "plate_carrier_2": 19,
  "trough_carrier_1": 25,
}


def standard_deck(with_tips: bool = True) -> STARDeck:
  """Build the standard deck: carriers in place, tip racks loaded, plate positions empty.

  Tip carrier 1 (track 1):  [0] 50 uL filter, [1] 300 uL filter, [2] 1000 uL filter, [3]-[4] empty
  Tip carrier 2 (track 7):  all positions empty (add racks per protocol, e.g. for the 96 head)
  Plate carrier 1 (track 13): 5 empty plate positions
  Plate carrier 2 (track 19): 5 empty plate positions
  Trough carrier 1 (track 25): 4 empty trough positions (200 mL troughs)
  """
  deck = STARDeck()

  tips1 = hamilton_tip_carrier_L5(name="tip_carrier_1")
  tips1[0] = hamilton_96_tiprack_50uL_filter(name="tips_50uL_filter_1", with_tips=with_tips)
  tips1[1] = hamilton_96_tiprack_300uL_filter(name="tips_300uL_filter_1", with_tips=with_tips)
  tips1[2] = hamilton_96_tiprack_1000uL_filter(name="tips_1000uL_filter_1", with_tips=with_tips)
  deck.assign_child_resource(tips1, track=TRACKS["tip_carrier_1"])

  deck.assign_child_resource(hamilton_tip_carrier_L5(name="tip_carrier_2"),
                             track=TRACKS["tip_carrier_2"])
  deck.assign_child_resource(hamilton_plate_carrier_L5_ac(name="plate_carrier_1"),
                             track=TRACKS["plate_carrier_1"])
  deck.assign_child_resource(hamilton_plate_carrier_L5_ac(name="plate_carrier_2"),
                             track=TRACKS["plate_carrier_2"])
  deck.assign_child_resource(Trough_CAR_4R200_A00(name="trough_carrier_1"),
                             track=TRACKS["trough_carrier_1"])
  return deck
