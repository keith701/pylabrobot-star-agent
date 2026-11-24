import argparse
from pathlib import Path

import nbformat

from star_agent.deck import DeckPlan
from star_agent.notebook import convert
from star_agent.runtime import _hardware_gate

ROOT = Path(__file__).resolve().parent.parent


def test_notebook_has_run_cell_and_no_main_guard(tmp_path):
  src = ROOT / "protocols/templates/serial_dilution.py"
  copy = tmp_path / "p.py"
  copy.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
  nb = nbformat.read(convert(copy), as_version=4)
  code = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
  assert "run_notebook_async" in code and "HARDWARE = False" in code
  assert '__name__ == "__main__"' not in code


def _deck():
  from pylabrobot.resources import hamilton_96_tiprack_300uL_filter

  plan = DeckPlan()
  plan.add(hamilton_96_tiprack_300uL_filter(name="t"), role="tips")
  return plan.build()


def test_hardware_refused_with_unverified_labware(monkeypatch):
  monkeypatch.setattr("star_agent.labware.unverified_labware_in", lambda deck: ["custom_plate"])
  monkeypatch.setattr("builtins.input", lambda *_: (_ for _ in ()).throw(AssertionError("asked")))
  args = argparse.Namespace(accept_unverified_labware=False)
  assert _hardware_gate(_deck(), "x", args) is False


def test_hardware_needs_typed_run(monkeypatch):
  monkeypatch.setattr("builtins.input", lambda *_: "yes")
  args = argparse.Namespace(accept_unverified_labware=False)
  assert _hardware_gate(_deck(), "x", args) is False
