"""Custom labware: plates, tubes and troughs the lab uses that are not in PyLabRobot's library.

Add each one as a function returning a PLR resource, then register it in CUSTOM_LABWARE so the
agent (and `star_agent.deck`) can find it by name. Every definition must record where its
dimensions came from (datasheet, measured with callipers, VENUS .rck/.ctr file) in its docstring.

Until a definition is checked against the real item on the deck, set `VERIFIED = False` in its
entry: the simulator will run it, but hand-off checklists will warn the operator.

To add one, use the `setup-deck` skill: the agent asks for the dimensions it needs.
"""

from __future__ import annotations

from typing import Callable, Dict, NamedTuple

from pylabrobot.resources import Resource


class LabwareEntry(NamedTuple):
  factory: Callable[[str], Resource]
  description: str
  source: str  # where the dimensions came from
  verified: bool  # checked against the real item on the STAR?


# Example (kept as a template; not registered):
#
# from pylabrobot.resources import Plate, Well, create_ordered_items_2d
# from pylabrobot.resources.well import WellBottomType, CrossSectionType
#
# def o2h_96_wellplate_example(name: str) -> Plate:
#   """Example 96-well plate. Dimensions from <datasheet / measured on DATE by NAME>."""
#   return Plate(
#     name=name, size_x=127.76, size_y=85.48, size_z=14.2, model="o2h_96_wellplate_example",
#     ordered_items=create_ordered_items_2d(
#       Well, num_items_x=12, num_items_y=8, dx=10.0, dy=7.0, dz=1.0,
#       item_dx=9.0, item_dy=9.0, size_x=6.9, size_y=6.9, size_z=10.67,
#       bottom_type=WellBottomType.FLAT, cross_section_type=CrossSectionType.CIRCLE,
#       max_volume=360,
#     ),
#   )

CUSTOM_LABWARE: Dict[str, LabwareEntry] = {
  # "o2h_96_wellplate_example": LabwareEntry(o2h_96_wellplate_example, "...", "...", False),
}


def get_labware(model: str, name: str) -> Resource:
  """Create custom labware by model name, or fall back to PyLabRobot's library."""
  if model in CUSTOM_LABWARE:
    return CUSTOM_LABWARE[model].factory(name)
  import pylabrobot.resources as plr_resources

  factory = getattr(plr_resources, model, None)
  if factory is None:
    raise KeyError(
      f"No labware called {model!r} in star_agent.labware.CUSTOM_LABWARE or pylabrobot.resources. "
      "Define it with the setup-deck skill."
    )
  return factory(name=name)


def unverified_labware_in(deck: Resource) -> list[str]:
  """Names of resources on the deck built from custom labware not yet checked on the real STAR."""
  unverified = {m for m, e in CUSTOM_LABWARE.items() if not e.verified}
  return [r.name for r in deck.get_all_children() if r.model in unverified]
