"""The automatic layout follows the lab's rules and the deck map renders."""

import pytest
from pylabrobot.resources import (
  agenbio_1_troughplate_100mL_Fl,
  cor_96_wellplate_360uL_Fb,
  hamilton_1_trough_200mL_Vb,
  hamilton_96_tiprack_300uL_filter,
)

from star_agent.deck import DeckPlan, LayoutError, layout_of
from star_agent.runtime import load_protocol_module, run_protocol


def _plan(n_tips=2, n_dest=2):
  plan = DeckPlan()
  # added deliberately out of order: roles, not the order of adding, decide left to right
  for i in range(n_dest):
    plan.add(cor_96_wellplate_360uL_Fb(name=f"dest_{i}"), role="destination")
  plan.add(hamilton_1_trough_200mL_Vb(name="trough"), role="source")
  plan.add(cor_96_wellplate_360uL_Fb(name="src"), role="source")
  for i in range(n_tips):
    plan.add(hamilton_96_tiprack_300uL_filter(name=f"tips_{i}"), role="tips")
  return plan


def test_left_to_right_tips_sources_destinations():
  placements, _ = layout_of(_plan().build())
  track = {p.resource_name: p.track for p in placements}
  assert track["tips_0"] == 1
  assert track["tips_0"] < track["trough"] < track["dest_0"]
  assert track["tips_0"] < track["src"] < track["dest_0"]


def test_fills_from_the_front_and_overflows_to_a_new_carrier():
  placements, _ = layout_of(_plan(n_tips=7).build())
  tips = sorted((p for p in placements if p.role == "tips"), key=lambda p: int(p.resource_name[5:]))
  assert [p.position for p in tips[:5]] == [1, 2, 3, 4, 5]
  assert {p.carrier_name for p in tips} == {"tip_carrier_1", "tip_carrier_2"}
  deck = _plan().build()
  assert deck.get_resource("tip_carrier_1").sites[0].resource.name == "tips_0"  # site 0 = front


def test_layout_is_deterministic():
  a = [(p.resource_name, p.track, p.position) for p in layout_of(_plan().build())[0]]
  b = [(p.resource_name, p.track, p.position) for p in layout_of(_plan().build())[0]]
  assert a == b


def test_reservoir_plate_goes_on_a_plate_carrier():
  plan = DeckPlan()
  plan.add(agenbio_1_troughplate_100mL_Fl(name="res"), role="source")
  (p,), _ = layout_of(plan.build())
  assert p.carrier_model == "hamilton_plate_carrier_L5_ac"


def test_pinned_items_use_requested_positions_on_separate_carriers():
  plan = DeckPlan()
  for name, group, position in [
    ("front_1", "rail_1", 1),
    ("back_1", "rail_1", 5),
    ("front_2", "rail_2", 1),
    ("back_2", "rail_2", 5),
  ]:
    plan.add(cor_96_wellplate_360uL_Fb(name=name), role="destination",
             carrier_group=group, position=position)

  deck = plan.build()
  placements, _ = layout_of(deck)
  by_name = {p.resource_name: p for p in placements}
  assert [(by_name[name].track, by_name[name].position) for name in
          ("front_1", "back_1", "front_2", "back_2")] == [
            (1, 1), (1, 5), (7, 1), (7, 5)
          ]
  assert deck.get_resource("plate_carrier_1").sites[1].resource is None


def test_pinned_position_requires_carrier_group():
  plan = DeckPlan()
  with pytest.raises(LayoutError, match="provided together"):
    plan.add(cor_96_wellplate_360uL_Fb(name="p"), role="destination", position=5)


def test_96_head_reach_is_checked():
  plan = DeckPlan()
  for i in range(40):  # 8 tip carriers push the destination out of the 96 head's reach
    plan.add(hamilton_96_tiprack_300uL_filter(name=f"t{i}"), role="tips")
  plan.add(cor_96_wellplate_360uL_Fb(name="far"), role="destination", head96=True)
  with pytest.raises(LayoutError, match="96 head"):
    plan.build()


def test_rejects_unknown_roles_and_duplicates():
  plan = DeckPlan()
  with pytest.raises(LayoutError):
    plan.add(cor_96_wellplate_360uL_Fb(name="p"), role="sink")
  plan.add(cor_96_wellplate_360uL_Fb(name="p"), role="source")
  with pytest.raises(LayoutError):
    plan.add(cor_96_wellplate_360uL_Fb(name="p"), role="source")


def test_deck_map_written(tmp_path, monkeypatch):
  import star_agent.runtime as runtime

  monkeypatch.setattr(runtime, "OUTPUT_DIR", tmp_path)
  _, b, p, params = load_protocol_module(
    runtime.REPO_ROOT / "protocols/templates/serial_dilution.py")
  r = run_protocol(b, p, params, name="map_test")
  page = r.deck_map_path.read_text(encoding="utf-8")
  assert "<svg" in page and "dilution_plate" in page and "TIP_CAR_480_A00" in page
  assert "Track 1" in page
