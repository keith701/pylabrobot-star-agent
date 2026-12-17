"""Automatic deck layout: protocols say WHAT they need, this decides WHERE it goes.

Carriers are loaded per run, so every protocol gets its own layout. The operator loads the deck
from the printable deck map (`outputs/<protocol>/deck_map.html`) and the checklist.

    plan = DeckPlan()
    tips = plan.add(hamilton_96_tiprack_300uL_filter(name="tips_1"), role="tips")
    src = plan.add(cor_96_wellplate_360uL_Fb(name="source_plate"), role="source", head96=True)
    plan.add(hamilton_1_trough_200mL_Vb(name="buffer_trough"), role="source")
    plan.add(cor_96_wellplate_360uL_Fb(name="assay_plate"), role="destination")
    deck = plan.build()

Layout rules (agreed with the lab, 2026-11-24; change them here and in knowledge/deck.md):
  1. Left to right by role: tips -> sources (plates, troughs, reservoirs) -> working plates
     (e.g. a dilution plate that is both filled and read from) -> destinations (final plates).
  2. Each role gets its own carriers; within a role, carriers appear in the order items were
     added, one carrier type at a time (plates on plate carriers, troughs on trough carriers).
  3. Carriers sit next to each other from track 1, with no gaps.
  4. Positions on a carrier fill from the FRONT (position 1 = front-most).
  5. The same protocol and parameters always give the same layout.
  6. Labware the 96 head uses (`head96=True`) must lie within its reach (x <= 974 mm, about the
     left 39 tracks); `build()` refuses a layout that breaks this.
Any carrier type can be used: the lab buys more carriers as needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from pylabrobot.resources import (
  Carrier,
  Plate,
  Resource,
  STARDeck,
  TipRack,
  Trough,
  Trough_CAR_4R200_A00,
  hamilton_plate_carrier_L5_ac,
  hamilton_tip_carrier_L5,
)

ROLES = ("tips", "source", "working", "destination")
TRACK_WIDTH = 22.5  # mm
NUM_TRACKS = 54
HEAD96_MAX_X = 974.0  # mm, channel A1 of the CoRe 96 head (STAR backend limit)

# Carrier factories, with the Hamilton part name the operator sees on the carrier / in VENUS.
CarrierFactory = Callable[[str], Carrier]
HAMILTON_PART = {
  "hamilton_tip_carrier_L5": "TIP_CAR_480_A00",
  "hamilton_plate_carrier_L5_ac": "PLT_CAR_L5AC_A00",
  "Trough_CAR_4R200_A00": "Trough_CAR_4R200_A00",
}
CARRIER_LABEL = {
  "hamilton_tip_carrier_L5": "tip carrier",
  "hamilton_plate_carrier_L5_ac": "plate carrier",
  "Trough_CAR_4R200_A00": "trough carrier (4 x 200 mL)",
}
# Troughs that need a specific trough carrier, by labware model.
TROUGH_CARRIERS: Dict[str, CarrierFactory] = {
  "hamilton_1_trough_200mL_Vb": Trough_CAR_4R200_A00,
  "hamilton_1_trough_200ml_Vb": Trough_CAR_4R200_A00,
  # 60 and 120 mL troughs: PyLabRobot has no confirmed carrier yet (Hamilton 194057 / 194058).
}


class LayoutError(ValueError):
  pass


def carrier_for(resource: Resource) -> CarrierFactory:
  """The carrier type a piece of labware goes on."""
  if isinstance(resource, TipRack):
    return hamilton_tip_carrier_L5
  if isinstance(resource, Trough) or resource.model in TROUGH_CARRIERS:
    if resource.model in TROUGH_CARRIERS:
      return TROUGH_CARRIERS[resource.model]
    raise LayoutError(
      f"{resource.name} ({resource.model}) is a trough with no known carrier. Pass carrier=... to "
      "DeckPlan.add, and add it to TROUGH_CARRIERS in star_agent/deck.py."
    )
  if isinstance(resource, Plate):  # includes SBS-footprint reservoirs such as 1-well troughplates
    return hamilton_plate_carrier_L5_ac
  raise LayoutError(
    f"No default carrier for {resource.name} ({type(resource).__name__}, {resource.model}). "
    "Pass carrier=... to DeckPlan.add (e.g. a tube carrier from pylabrobot.resources)."
  )


@dataclass
class _Item:
  resource: Resource
  role: str
  carrier: CarrierFactory
  head96: bool
  carrier_group: Optional[str]
  position: Optional[int]


@dataclass
class Placement:
  resource_name: str
  role: str
  carrier_name: str
  carrier_model: str
  track: int  # left edge
  position: int  # 1 = front


class DeckPlan:
  def __init__(self) -> None:
    self._items: List[_Item] = []

  def add(self, resource: Resource, role: str, carrier: Optional[CarrierFactory] = None,
          head96: bool = False, carrier_group: Optional[str] = None,
          position: Optional[int] = None) -> Resource:
    """Ask for a piece of labware on the deck. Returns the same resource, so you can set starting
    volumes on it straight away.

    role:    "tips", "source", "working" or "destination" (decides left-to-right order)
    carrier: override the carrier type (normally chosen from the labware type)
    head96:  True if the 96 head uses it (checked against the head's reach)
    carrier_group and position: put this item at a 1-based position on a dedicated carrier
    """
    if role not in ROLES:
      raise LayoutError(f"role must be one of {ROLES}, not {role!r}")
    if any(i.resource.name == resource.name for i in self._items):
      raise LayoutError(f"Two items are called {resource.name!r}")
    if (carrier_group is None) != (position is None):
      raise LayoutError("carrier_group and position must be provided together")
    if position is not None and (
        isinstance(position, bool) or not isinstance(position, int) or position < 1
    ):
      raise LayoutError("position must be a positive, 1-based integer")
    self._items.append(
      _Item(resource, role, carrier or carrier_for(resource), head96, carrier_group, position)
    )
    return resource

  def build(self) -> STARDeck:
    deck = STARDeck()
    placements: List[Placement] = []
    track = 1
    counters: Dict[str, int] = {}
    for role in ROLES:
      # group this role's items by carrier type, in order of first appearance
      groups: Dict[Tuple[CarrierFactory, Optional[str]], List[_Item]] = {}
      for item in self._items:
        if item.role == role:
          groups.setdefault((item.carrier, item.carrier_group), []).append(item)
      for (factory, carrier_group), items in groups.items():
        kind = CARRIER_LABEL.get(factory.__name__, factory.__name__).split(" ")[0]
        if carrier_group is not None:
          counters[kind] = counters.get(kind, 0) + 1
          carrier = factory(f"{kind}_carrier_{counters[kind]}")
          width = round(carrier.get_size_x() / TRACK_WIDTH)
          if track + width - 1 > NUM_TRACKS:
            raise LayoutError(
              f"The protocol needs more than the deck's {NUM_TRACKS} tracks. Use fewer tip racks "
              "or plates per run, or split the protocol."
            )
          n_sites = len(carrier.sites)
          positions = [item.position for item in items]
          if (
              len(items) > n_sites
              or len(set(positions)) != len(positions)
              or any(pos is None or pos > n_sites for pos in positions)
          ):
            raise LayoutError(
              f"Items in carrier group {carrier_group!r} need unique positions from 1 to "
              f"{n_sites}."
            )
          for item in items:
            pos = item.position
            assert pos is not None
            carrier[pos - 1] = item.resource
            placements.append(Placement(item.resource.name, role, carrier.name, carrier.model,
                                        track, pos))
          deck.assign_child_resource(carrier, track=track)
          track += width
          continue
        start = 0
        while start < len(items):
          counters[kind] = counters.get(kind, 0) + 1
          carrier = factory(f"{kind}_carrier_{counters[kind]}")
          width = round(carrier.get_size_x() / TRACK_WIDTH)
          if track + width - 1 > NUM_TRACKS:
            raise LayoutError(
              f"The protocol needs more than the deck's {NUM_TRACKS} tracks. Use fewer tip racks "
              "or plates per run, or split the protocol."
            )
          n_sites = len(carrier.sites)
          for pos, item in enumerate(items[start:start + n_sites]):
            carrier[pos] = item.resource
            placements.append(Placement(item.resource.name, role, carrier.name, carrier.model,
                                        track, pos + 1))
          deck.assign_child_resource(carrier, track=track)
          track += width
          start += n_sites

    for item in self._items:
      if item.head96:
        a1 = item.resource.get_all_items()[0] if hasattr(item.resource, "get_all_items") else None
        x = (a1 or item.resource).get_absolute_location("c", "c", "b").x
        if x > HEAD96_MAX_X:
          raise LayoutError(
            f"{item.resource.name} is out of the 96 head's reach (x = {x:.0f} mm > "
            f"{HEAD96_MAX_X:.0f} mm). Move it to an earlier role or use fewer items to its left."
          )

    deck.star_agent_layout = {  # type: ignore[attr-defined]
      "placements": placements,
      "roles": {i.resource.name: i.role for i in self._items},
    }
    return deck


def layout_of(deck) -> Tuple[List[Placement], Dict[str, str]]:
  """Placements and roles recorded by DeckPlan.build (empty if the deck was built by hand)."""
  info = getattr(deck, "star_agent_layout", None) or {"placements": [], "roles": {}}
  return info["placements"], info["roles"]


def hamilton_part(carrier_model: str) -> str:
  return HAMILTON_PART.get(carrier_model, carrier_model)
