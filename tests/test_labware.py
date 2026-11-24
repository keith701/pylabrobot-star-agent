"""Custom labware: the template converts datasheet numbers correctly, every registered item builds
and survives a simulated transfer, and the loader refuses inconsistent definitions."""

import pytest
from pylabrobot.resources import cor_96_wellplate_360uL_Fb, hamilton_96_tiprack_300uL_filter

import star_agent.labware as labware
from star_agent.deck import standard_deck
from star_agent.labware import CUSTOM_LABWARE, LabwareEntry, register
from star_agent.labware._template import LABWARE as TEMPLATE
from star_agent.runtime import run_protocol


def test_template_matches_pylabrobot_corning_3603():
  ours = TEMPLATE.factory(name="a")
  ref = cor_96_wellplate_360uL_Fb(name="b")
  for w_ours, w_ref in zip(ours.get_all_items(), ref.get_all_items()):
    assert w_ours.location.x == pytest.approx(w_ref.location.x, abs=0.05)
    assert w_ours.location.y == pytest.approx(w_ref.location.y, abs=0.05)
    assert w_ours.location.z == pytest.approx(w_ref.location.z, abs=0.05)
    assert w_ours.get_size_z() == pytest.approx(w_ref.get_size_z(), abs=0.05)


ENTRIES = list(CUSTOM_LABWARE.values()) + [TEMPLATE]


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e.model)
def test_labware_works_in_simulation(entry):
  """Fill the first well-like container, and move liquid out of and back into it."""

  def build_deck(params):
    deck = standard_deck(with_tips=False)
    deck.get_resource("tip_carrier_2")[0] = hamilton_96_tiprack_300uL_filter(name="t")
    deck.get_resource("plate_carrier_1")[0] = item = entry.factory(name="item")
    first = item.get_all_items()[0] if hasattr(item, "get_all_items") else item
    first.tracker.set_volume(min(100, first.max_volume))
    return deck

  async def protocol(lh, params):
    item = lh.deck.get_resource("item")
    first = item.get_all_items()[0] if hasattr(item, "get_all_items") else item
    await lh.pick_up_tips(lh.deck.get_resource("t")["A1"])
    await lh.aspirate([first], vols=[10])
    await lh.dispense([first], vols=[10])
    await lh.discard_tips()

  r = run_protocol(build_deck, protocol, {}, name="labware_check", write_outputs=False)
  assert r.ok, r.error_detail


def test_registry_refusals():
  with pytest.raises(ValueError, match="already exists in PyLabRobot"):
    register(LabwareEntry(cor_96_wellplate_360uL_Fb, "dup", "x"))
  with pytest.raises(ValueError, match="source"):
    register(LabwareEntry(TEMPLATE.factory, "no source", " "))


def test_import_by_name(monkeypatch):
  monkeypatch.setitem(CUSTOM_LABWARE, TEMPLATE.model, TEMPLATE)
  assert labware.example_96_wellplate_360uL_Fb is TEMPLATE.factory
  assert labware.get_labware(TEMPLATE.model, "p").model == TEMPLATE.model
