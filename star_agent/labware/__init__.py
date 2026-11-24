"""Custom labware: plates, tubes and reservoirs the lab uses that are not in PyLabRobot's library.

One file per item in this folder (see README.md and _template.py). Every file that does not start
with an underscore is loaded automatically, so adding labware never means editing this file.

Use it in a protocol like any PyLabRobot labware:

    from star_agent.labware import o2h_96_wellplate_example        # by name
    carrier[0] = plate = o2h_96_wellplate_example(name="source_plate")

    from star_agent.labware import get_labware                      # or by model name
    plate = get_labware("o2h_96_wellplate_example", name="source_plate")

List what exists:  python -m star_agent.labware            (custom labware)
                   python -m star_agent.labware wellplate  (also searches PyLabRobot's library)
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from pylabrobot.resources import Plate, Resource, Well, create_ordered_items_2d
from pylabrobot.resources.well import CrossSectionType, WellBottomType


@dataclass(frozen=True)
class LabwareEntry:
  """One custom labware item. Each labware file defines `LABWARE = LabwareEntry(...)`."""

  factory: Callable[..., Resource]  # function(name) -> resource; its __name__ is the model name
  description: str  # what it is, product / catalogue number
  source: str  # where the dimensions came from: datasheet (link), callipers (who, when), VENUS file
  verified: bool = False  # True only once checked on the real STAR (then record a lesson)

  @property
  def model(self) -> str:
    return self.factory.__name__


CUSTOM_LABWARE: Dict[str, LabwareEntry] = {}


def register(entry: LabwareEntry) -> LabwareEntry:
  """Add an entry to the registry, checking it is consistent. Called for every labware file."""
  import pylabrobot.resources as plr_resources

  model = entry.model
  if model in CUSTOM_LABWARE and CUSTOM_LABWARE[model] is not entry:
    raise ValueError(f"Two custom labware definitions are called {model!r}")
  if hasattr(plr_resources, model):
    raise ValueError(f"{model!r} already exists in PyLabRobot's library: use that, or rename yours")
  if not entry.source.strip():
    raise ValueError(f"{model}: say where the dimensions came from (`source`)")
  built = entry.factory(name="check")
  if built.model != model:
    raise ValueError(
      f"{model}: the resource's model is {built.model!r}; set model=<function>.__name__ so the "
      "checklist can recognise it"
    )
  CUSTOM_LABWARE[model] = entry
  return entry


def _load_all() -> None:
  for info in pkgutil.iter_modules(__path__):
    if info.name.startswith("_"):
      continue
    module = importlib.import_module(f"{__name__}.{info.name}")
    entry = getattr(module, "LABWARE", None)
    if not isinstance(entry, LabwareEntry):
      raise TypeError(f"star_agent/labware/{info.name}.py must define LABWARE = LabwareEntry(...)")
    register(entry)
    # Importing the submodule set `star_agent.labware.<model>` to the module (file and function
    # share a name), which would hide __getattr__ below. Point the name at the factory instead.
    setattr(sys.modules[__name__], entry.model, entry.factory)


def __getattr__(attr: str):
  """`from star_agent.labware import <model>` returns that labware's factory function."""
  if attr in CUSTOM_LABWARE:
    return CUSTOM_LABWARE[attr].factory
  raise AttributeError(attr)


def get_labware(model: str, name: str) -> Resource:
  """Create custom labware by model name, or fall back to PyLabRobot's library."""
  if model in CUSTOM_LABWARE:
    return CUSTOM_LABWARE[model].factory(name=name)
  import pylabrobot.resources as plr_resources

  factory = getattr(plr_resources, model, None)
  if factory is None:
    raise KeyError(
      f"No labware called {model!r} in star_agent/labware/ or pylabrobot.resources. "
      "Define it (see star_agent/labware/README.md) or ask the agent to (add-labware skill)."
    )
  return factory(name=name)


def unverified_labware_in(deck: Resource) -> List[str]:
  """Names of resources on the deck built from custom labware not yet checked on the real STAR."""
  unverified = {m for m, e in CUSTOM_LABWARE.items() if not e.verified}
  return [r.name for r in deck.get_all_children() if r.model in unverified]


def make_plate(
  name: str,
  model: str,
  *,
  size_x: float,
  size_y: float,
  size_z: float,
  num_cols: int,
  num_rows: int,
  a1_centre_from_left: float,
  a1_centre_from_back: float,
  pitch_x: float,
  pitch_y: float,
  well_size_x: float,
  well_size_y: float,
  well_depth: float,
  well_base_z: float,
  bottom_thickness: float,
  bottom_type: WellBottomType,
  max_volume: float,
  round_wells: bool = True,
) -> Plate:
  """Build a plate from the numbers a datasheet gives. All lengths in mm, volume in uL.

  x/y (datasheet style, converted here to PyLabRobot's front-left-corner convention):
    size_x, size_y      footprint (SBS: 127.76 x 85.48)
    a1_centre_from_left distance from the plate's LEFT edge to the centre of well A1
    a1_centre_from_back distance from the plate's BACK (top, row A side) edge to the centre of A1
    pitch_x, pitch_y    centre-to-centre well spacing (96-well: 9.0, 384-well: 4.5)
    well_size_x/y       inside size of the well at the top (diameter for round wells)
  z (PyLabRobot's own terms - compare with a similar plate in pylabrobot.resources):
    size_z              overall plate height
    well_base_z         height of the underside of the well (outside) above the plate's base
    well_depth          height of the well from its underside to its top (outside)
    bottom_thickness    thickness of the well floor (PyLabRobot: material_z_thickness)
  """
  dx = a1_centre_from_left - well_size_x / 2
  h1_centre_from_front = size_y - a1_centre_from_back - (num_rows - 1) * pitch_y
  dy = h1_centre_from_front - well_size_y / 2
  return Plate(
    name=name,
    size_x=size_x,
    size_y=size_y,
    size_z=size_z,
    model=model,
    ordered_items=create_ordered_items_2d(
      Well,
      num_items_x=num_cols,
      num_items_y=num_rows,
      dx=dx,
      dy=dy,
      dz=well_base_z,
      item_dx=pitch_x,
      item_dy=pitch_y,
      size_x=well_size_x,
      size_y=well_size_y,
      size_z=well_depth,
      material_z_thickness=bottom_thickness,
      bottom_type=bottom_type,
      cross_section_type=CrossSectionType.CIRCLE if round_wells else CrossSectionType.RECTANGLE,
      max_volume=max_volume,
      name_prefix=name,
    ),
  )


def _main(argv: List[str]) -> None:
  query: Optional[str] = argv[0].lower() if argv else None
  print("Custom labware (star_agent/labware/):")
  for model, e in sorted(CUSTOM_LABWARE.items()):
    if query and query not in model.lower() and query not in e.description.lower():
      continue
    flag = "verified" if e.verified else "NOT verified on the STAR"
    print(f"  {model}: {e.description} [{flag}; source: {e.source}]")
  if not CUSTOM_LABWARE:
    print("  (none yet)")
  if query:
    import pylabrobot.resources as plr_resources

    hits = sorted(n for n in dir(plr_resources)
                  if query in n.lower() and not n.startswith("_")
                  and callable(getattr(plr_resources, n))
                  and not isinstance(getattr(plr_resources, n), type))
    print(f"\nPyLabRobot library matches for {query!r}:")
    print("  " + ("\n  ".join(hits) if hits else "(none)"))


_load_all()

if __name__ == "__main__":
  _main(sys.argv[1:])
