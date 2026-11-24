import pytest
from pylabrobot.resources import hamilton_96_tiprack_300uL_filter, set_tip_tracking

from star_agent.helpers import OutOfTipsError, next_tips, racks_needed, split_volume, tip_volume_for


def test_next_tips_walks_columns():
  set_tip_tracking(True)
  rack = hamilton_96_tiprack_300uL_filter(name="r")
  first = next_tips([rack])
  assert first[0] is rack.get_item("A1") and len(first) == 8
  for s in first:
    s.tracker.remove_tip()
  second = next_tips([rack])
  assert second[0] is rack.get_item("A2")


def test_out_of_tips():
  rack = hamilton_96_tiprack_300uL_filter(name="r", with_tips=False)
  with pytest.raises(OutOfTipsError):
    next_tips([rack])


def test_tip_and_split():
  assert tip_volume_for(40) == 50 and tip_volume_for(46) == 300 and tip_volume_for(500) == 1000
  assert split_volume(2500, 900) == [833.333] * 3


def test_racks_needed():
  assert racks_needed(88) == 1 and racks_needed(97) == 2 and racks_needed(96 * 3) == 3
