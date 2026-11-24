"""Small helpers that protocols reuse. Keep these generic and well tested (tests/test_helpers.py)."""

from __future__ import annotations

from typing import List, Sequence

from pylabrobot.resources import Plate, TipRack, TipSpot, Well

from star_agent import config


class OutOfTipsError(RuntimeError):
  pass


def next_tips(racks: Sequence[TipRack], n: int = config.NUM_CHANNELS) -> List[TipSpot]:
  """The next n tips for the 8 channels: the first column (back to front) holding n tips in a row.

  Takes tips from columns left to right across the racks given. Uses tip tracking, so tips already
  picked up in this run are skipped.
  """
  if not 1 <= n <= config.NUM_CHANNELS:
    raise ValueError(f"n must be 1..{config.NUM_CHANNELS}")
  for rack in racks:
    for col in range(rack.num_items_x):
      spots = [rack.get_item((row, col)) for row in range(rack.num_items_y)]
      present = [s for s in spots if s.has_tip()]
      if len(present) >= n:
        return present[:n]
  raise OutOfTipsError(
    f"No column with {n} tips left in {[r.name for r in racks]}. Add a tip rack to the deck."
  )


def full_rack(racks: Sequence[TipRack]) -> TipRack:
  """The first completely full rack, for the 96 head."""
  for rack in racks:
    if all(s.has_tip() for s in rack.get_all_items()):
      return rack
  raise OutOfTipsError(f"No full tip rack left for the 96 head in {[r.name for r in racks]}.")


def column(plate: Plate, col: int) -> List[Well]:
  """Wells of a 1-based column, back (A) to front."""
  return [plate.get_item((row, col - 1)) for row in range(plate.num_items_y)]


def tip_volume_for(volume: float, available: Sequence[int] = config.TIP_VOLUMES,
                   headroom: float = 0.9) -> int:
  """Smallest stocked tip that holds `volume` with some headroom (default: use <=90% of the tip)."""
  for v in sorted(available):
    if volume <= v * headroom:
      return v
  raise ValueError(
    f"{volume} uL is more than the largest tip ({max(available)} uL) holds with headroom; "
    "split it into several transfers."
  )


def split_volume(volume: float, max_per_transfer: float) -> List[float]:
  """Split a volume into equal transfers of at most max_per_transfer."""
  import math

  k = max(1, math.ceil(volume / max_per_transfer - 1e-9))
  return [round(volume / k, 3)] * k


def racks_needed(num_tips: int, per_rack: int = 96, whole_columns: bool = True) -> int:
  """Tip racks needed for `num_tips` tips taken by the 8 channels (in whole columns of 8 by
  default, as `next_tips` takes them) or by the 96 head (pass num_tips = 96 * pick-ups)."""
  import math

  if whole_columns:
    num_tips = math.ceil(num_tips / 8) * 8
  return max(1, math.ceil(num_tips / per_rack))
