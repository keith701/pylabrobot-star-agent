import pytest

from star_agent.liquids import NoLiquidClassError, available_modes, find_class, to_liquid


def test_aliases():
  assert to_liquid("PBS").name == "WATER"
  assert to_liquid("dmso").name == "DMSO"
  with pytest.raises(ValueError):
    to_liquid("unobtainium")


def test_class_found_for_common_cases():
  for tip in (50, 300, 1000):
    assert find_class("water", tip, True, "jet_empty") is not None
  assert find_class("DMSO", 300, True, "surface_empty") is not None
  assert find_class("water", 300, True, "jet_empty", head96=True) is not None


def test_missing_class_explains_alternatives():
  # Serum on the 96 head only exists for 300 uL non-filter tips.
  with pytest.raises(NoLiquidClassError) as e:
    find_class("serum", 50, True, "jet_empty", head96=True)
  assert "300 uL" in str(e.value)
  assert available_modes("serum", 300, False, head96=True)
